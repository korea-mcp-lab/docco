import asyncio
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict, Any
from app.core.auth import get_current_user
from app.db.session import get_db_session
from app.crud import crud_chat
from app.core.sse_manager import sse_manager
from app.core.graph import super_visor, AgentConfig 
from langchain_core.messages import AIMessage, ToolMessage
import json
from app.schemas.chatrooms import MessageCreate

router = APIRouter()

async def send_heartbeat(room_id: int):
    """
    SSE 연결 유지를 위해 5초마다 'thinking' 메시지를 전송하는
    백그라운드 Heartbeat 태스크입니다.
    """
    try:
        while True:
            await asyncio.sleep(5) # 5초 대기
            heartbeat_data = {"type": "thinking"}
            await sse_manager.broadcast(
                room_id,
                f"data: {json.dumps(heartbeat_data, ensure_ascii=False)}\n\n"
            )
            # print(f"Sent heartbeat to room {room_id}") # (디버그용 로그)
            
    except asyncio.CancelledError:
        # 태스크가 취소되면(정상 종료) 루프를 빠져나갑니다.
        print(f"Heartbeat task cancelled for room {room_id}")
    except Exception as e:
        # 기타 예외 처리 (e.g., broadcast 실패)
        print(f"Heartbeat task error for room {room_id}: {e}")
        
async def process_and_broadcast_message(
    config: AgentConfig
):
    """
    [백그라운드 작업] AI 에이전트의 ReAct 과정을 스트리밍하고 SSE로 전송 및 DB에 저장합니다.
    (Heartbeat 기능 추가)
    """
    
    # --- 1. 변수 초기화 ---
    final_ai_response_chunks: List[str] = []
    chat_room_id = config.thread_id 

    # --- 1.5. Heartbeat 태스크 시작 ---
    heartbeat_task = asyncio.create_task(send_heartbeat(chat_room_id))

    try:
        # --- 2. AI 에이전트 스트리밍 및 SSE 전송 ---
        async for message_chunk in super_visor.astream(config):
            
            sse_data: Dict[str, Any] | None = None
            
            if isinstance(message_chunk, AIMessage):
                if message_chunk.tool_calls:
                    sse_data = {
                        "type": "tool_call",
                        "tool_calls": [
                            {
                                "name": tc.get("name"), 
                                "args": tc.get("args"), 
                                "id": tc.get("id")
                            } 
                            for tc in message_chunk.tool_calls
                        ]
                    }
                elif message_chunk.content:
                    content_str = str(message_chunk.content)
                    if content_str:
                        final_ai_response_chunks.append(content_str)
                        
                        sse_data = {
                            "type": "content",
                            "content": content_str
                        }

            elif isinstance(message_chunk, ToolMessage):
                sse_data = {
                    "type": "tool_result",
                    "tool_call_id": message_chunk.tool_call_id,
                    "content": str(message_chunk.content)
                }

            # --- 3. SSE 브로드캐스팅 ---
            if sse_data:
                await sse_manager.broadcast(
                    chat_room_id, 
                    f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
                )

        # --- 4. 스트리밍 종료 신호 [DONE] 전송 ---
        await sse_manager.broadcast(
            chat_room_id, 
            f"data: {json.dumps({'type': 'done'})}\n\n"
        )

    except Exception as e:
        # --- 5. 스트리밍 오류 처리 ---
        print(f"Agent 스트리밍 오류 (Room: {chat_room_id}): {e}")
        error_data = {"type": "error", "message": f"스트리밍 중 오류 발생: {str(e)}"}
        try:
            await sse_manager.broadcast(
                chat_room_id, 
                f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
            )
        except Exception as broadcast_error:
            print(f"오류 브로드캐스팅 실패 (Room: {chat_room_id}): {broadcast_error}")
        
    finally:
        # --- 5.5. Heartbeat 태스크 종료 ---
        # 스트림이 정상 종료되거나 오류가 발생해도 항상 heartbeat를 중단합니다.
        heartbeat_task.cancel()
        try:
            # 태스크가 완전히 취소될 때까지 대기
            await heartbeat_task
        except asyncio.CancelledError:
            pass # 취소되는 것이 정상이므로 예외를 무시합니다.

    # --- 6. 최종 응답 DB 저장 ---
    final_content = "".join(final_ai_response_chunks)
    
    if not final_content:
        print(f"AI 최종 응답이 비어있어 (Room: {chat_room_id}) DB에 저장하지 않습니다.")
        return

    async for db in get_db_session():
        try:
            ai_message_in = MessageCreate(content=final_content)
            
            await crud_chat.create_message(
                db=db,
                message_in=ai_message_in,
                chat_room_id=chat_room_id,
                user_id=None, 
                role="ai"
            )
            await db.commit()
            print(f"AI 응답 DB 저장 성공 (Room: {chat_room_id})")

        except Exception as e:
            print(f"AI 응답 DB 저장 실패 (Room: {chat_room_id}): {e}")
            await db.rollback()

async def sse_generator(
    room_id: int, 
    user_id: int,
    db: AsyncSession,
    use_multi_agent: bool = False  # Multi-Agent 모드 플래그 추가
):
    # --- 1. 채팅방 접근 권한 확인 ---
    db_chat = await crud_chat.get_chat_room_by_owner(db, room_id, user_id)
    if db_chat is None:
        # 권한이 없거나 방이 존재하지 않으면 에러 메시지 전송 후 종료
        yield f"data: {json.dumps({'type': 'error', 'message': 'Forbidden or Not Found'})}\n\n"
        return

    # --- 2. SSE 매니저에 연결 및 큐 생성 ---
    queue = await sse_manager.connect(room_id)
    try:
        # --- 3. 메시지 대기 및 전송 루프 ---
        while True:
            message = await queue.get()
            yield message 
            
            # print(message) # (디버그용)
            
            # --- 4. 종료 조건 확인 ---
            # data: 로 시작하는 유효한 SSE 메시지인지 확인
            if message.startswith("data: "):
                try:
                    # JSON 파싱을 위해 앞의 "data: "와 뒤의 "\n\n" 제거
                    data_str = message[len("data: "):].strip()
                    if not data_str:
                        continue
                        
                    data_json = json.loads(data_str)
                    
                    # 'done' 또는 'error' 타입 수신 시 클라이언트 연결 종료
                    if data_json.get("type") == "done" or data_json.get("type") == "error":
                        print(f"SSE: 'done' 또는 'error' 수신, {room_id} 연결 종료")
                        break
                
                except json.JSONDecodeError:
                    # JSON 파싱 실패 시 (e.g., "data: [ERROR]...")
                    if "[ERROR]" in message:
                        print(f"SSE: '[ERROR]' 수신, {room_id} 연결 종료")
                        break
                    else:
                        print(f"SSE: JSON 파싱 불가 메시지 수신 (무시): {message}")
            
    except asyncio.CancelledError:
        # 클라이언트가 연결을 끊었을 때
        print(f"SSE: Client disconnected from room {room_id}")
    finally:
        # --- 5. 연결 종료 및 큐 정리 ---
        sse_manager.disconnect(room_id, queue)
        print(f"SSE: Connection cleanup for room {room_id}")

@router.get("/{chat_room_id}/messages")
async def stream_chat_events(
    chat_room_id: int,
    use_multi_agent: bool = False,  # Multi-Agent 모드 활성화 플래그
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """
    지정된 채팅방의 실시간 이벤트를 SSE (Server-Sent Events)로 스트리밍합니다.
    
    Args:
        chat_room_id: 채팅방 ID
        use_multi_agent: True일 경우 Multi-Agent Supervisor 모드로 동작 (기본값: False)
        current_user: 현재 로그인한 사용자
        db: 데이터베이스 세션
    """
    # Multi-Agent 모드 정보를 로그로 출력
    mode_str = "Multi-Agent" if use_multi_agent else "Single-Agent"
    print(f"[Streaming] {mode_str} 모드로 채팅방 {chat_room_id} 스트리밍 시작")
    
    generator = sse_generator(chat_room_id, current_user.id, db, use_multi_agent)
    return StreamingResponse(generator, media_type="text/event-stream")