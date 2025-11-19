"""FastAPI 기반 LangGraph 서버 엔트리포인트."""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from server.config import Settings, get_settings
from server.graph.runner import GraphRunner, GraphResult, graph_runner
from server.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
if not any(isinstance(handler, logging.StreamHandler) for handler in logger.handlers):
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(stream_handler)
logger.propagate = False


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """애플리케이션 시작/종료 후크."""

    logger.info("🚀 LangGraph 서버가 시작됩니다.")
    settings = get_settings()
    try:
        graph_runner.configure(settings)
        logger.info("✅ LangGraph 그래프 초기화 완료: %s", settings.resolved_workspace)
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("LangGraph 그래프 초기화 실패: %s", exc)

    try:
        yield
    finally:
        logger.info("👋 LangGraph 서버가 종료됩니다.")


app = FastAPI(
     root_path="/extension",
    title="DocCo LangGraph Server",
    version="0.1.0",
    lifespan=lifespan,
)


async def get_graph_runner() -> GraphRunner:
    """DI 컨테이너용 GraphRunner 의존성."""

    return graph_runner


def ensure_settings(settings: Settings = Depends(get_settings)) -> Settings:
    """필수 설정 확인."""

    if not settings.openai_api_key:
        logger.warning("OPENAI_API_KEY가 설정되지 않았습니다.")
    return settings


@app.get("/health")
async def health(settings: Settings = Depends(ensure_settings)) -> dict:
    """서버 헬스체크."""

    return {
        "status": "ok",
        "workspace": str(settings.resolved_workspace),
        "langsmith": settings.langsmith_enable,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(
    request: ChatRequest,
    settings: Settings = Depends(ensure_settings),
    runner: GraphRunner = Depends(get_graph_runner),
) -> ChatResponse:
    """LangGraph 그래프를 실행하는 메인 엔드포인트."""

    payload = {
        "input": request.input,
        "workspace": request.workspace or str(settings.resolved_workspace),
        "conversation_id": request.conversation_id,
    }

    input_text = (payload["input"] or "").replace("\n", " ")
    input_preview = input_text[:120]
    input_ellipsis = "…" if len(input_text) > len(input_preview) else ""
    logger.info(
        "📨 /chat 요청 수신 — conversation=%s workspace=%s input='%s%s'",
        payload["conversation_id"],
        payload["workspace"],
        input_preview,
        input_ellipsis,
    )

    try:
        result: GraphResult = await runner.ainvoke(payload)
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("LangGraph 실행 중 오류가 발생했습니다.")
        raise HTTPException(status_code=500, detail="LangGraph 실행 실패") from exc

    output_text = (result.output or "").replace("\n", " ")
    output_preview = output_text[:120]
    output_ellipsis = "…" if len(output_text) > len(output_preview) else ""
    logger.info(
        "✅ /chat 응답 완료 — conversation=%s trace=%s output_preview='%s%s'",
        result.conversation_id,
        result.trace_id,
        output_preview,
        output_ellipsis,
    )

    return ChatResponse(
        output=result.output,
        conversation_id=result.conversation_id,
        trace_id=result.trace_id,
        task_results=result.task_results,
        progress_log=result.progress_log,
        plan_preview=result.plan_preview,
        file_changes=result.file_changes,
    )


@app.post("/chat/stream")
async def chat_stream_endpoint(
    request: ChatRequest,
    settings: Settings = Depends(ensure_settings),
    runner: GraphRunner = Depends(get_graph_runner),
) -> StreamingResponse:
    """LangGraph 그래프를 스트리밍 모드로 실행하는 엔드포인트."""

    payload = {
        "input": request.input,
        "workspace": request.workspace or str(settings.resolved_workspace),
        "conversation_id": request.conversation_id,
    }

    input_text = (payload["input"] or "").replace("\n", " ")
    input_preview = input_text[:120]
    input_ellipsis = "…" if len(input_text) > len(input_preview) else ""
    logger.info(
        "📨 /chat/stream 요청 수신 — conversation=%s workspace=%s input='%s%s'",
        payload["conversation_id"],
        payload["workspace"],
        input_preview,
        input_ellipsis,
    )

    async def generate_stream() -> AsyncIterator[str]:
        """스트림 생성기: 각 progress 메시지와 최종 결과를 JSON 라인으로 즉시 전송합니다."""
        import asyncio

        # asyncio.Queue를 사용하여 progress 메시지를 즉시 전송
        progress_queue: asyncio.Queue[str] = asyncio.Queue()
        stream_done = False

        async def progress_callback(message: str) -> None:
            """progress 메시지를 즉시 queue에 추가하여 스트림으로 전송합니다."""
            progress_data = {"type": "progress", "message": message}
            await progress_queue.put(json.dumps(progress_data, ensure_ascii=False))
            # 이벤트 루프에 제어권 양보하여 즉시 전송 보장
            await asyncio.sleep(0)

        async def run_astream() -> None:
            """astream을 실행하고 결과를 queue에 추가합니다."""
            nonlocal stream_done
            try:
                async for result in runner.astream(payload, progress_callback):
                    # 최종 결과를 queue에 추가
                    result_data = {
                        "type": "result",
                        "data": {
                            "output": result.output,
                            "conversation_id": result.conversation_id,
                            "trace_id": result.trace_id,
                            "task_results": result.task_results,
                            "progress_log": result.progress_log,
                            "plan_preview": result.plan_preview,
                            "file_changes": result.file_changes,
                        },
                    }
                    await progress_queue.put(json.dumps(result_data, ensure_ascii=False))
                    
                    output_text = (result.output or "").replace("\n", " ")
                    output_preview = output_text[:120]
                    output_ellipsis = "…" if len(output_text) > len(output_preview) else ""
                    logger.info(
                        "✅ /chat/stream 응답 완료 — conversation=%s trace=%s output_preview='%s%s'",
                        result.conversation_id,
                        result.trace_id,
                        output_preview,
                        output_ellipsis,
                    )
            except NotImplementedError as exc:
                error_data = {"type": "error", "message": str(exc)}
                await progress_queue.put(json.dumps(error_data, ensure_ascii=False))
                logger.error("❌ /chat/stream 실행 실패 (NotImplemented): %s", exc)
            except Exception as exc:  # pylint: disable=broad-except
                logger.exception("LangGraph 스트리밍 실행 중 오류가 발생했습니다.")
                error_data = {"type": "error", "message": "LangGraph 실행 실패"}
                await progress_queue.put(json.dumps(error_data, ensure_ascii=False))
            finally:
                stream_done = True
                # 종료 신호를 queue에 추가
                await progress_queue.put(None)

        # astream을 백그라운드에서 실행
        stream_task = asyncio.create_task(run_astream())

        # queue에서 메시지를 읽어 스트림으로 즉시 전송
        try:
            while True:
                message = await progress_queue.get()
                if message is None:
                    # 종료 신호
                    break
                yield message + "\n"
                # 이벤트 루프에 제어권 양보하여 즉시 전송 보장
                await asyncio.sleep(0)
            
            # 스트림 작업 완료 대기
            await stream_task
        except Exception as exc:  # pylint: disable=broad-except
            logger.exception("스트림 생성 중 오류가 발생했습니다.")
            error_data = {"type": "error", "message": "스트림 생성 실패"}
            yield json.dumps(error_data, ensure_ascii=False) + "\n"

    return StreamingResponse(
        generate_stream(),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # nginx 등 프록시에서 버퍼링 방지
        },
    )

