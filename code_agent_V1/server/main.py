"""FastAPI 기반 LangGraph 서버 엔트리포인트."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, HTTPException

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

