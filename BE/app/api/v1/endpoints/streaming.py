import asyncio
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.auth import get_current_user
from app.db.session import get_db_session
from app.crud import crud_chat
from app.core.sse_manager import sse_manager
from app.core.graph import super_visor, AgentConfig 
from langchain_core.messages import AIMessage, ToolMessage
import json
from app.schemas.chatrooms import MessageCreate

router = APIRouter()

async def process_and_broadcast_message(
    config: AgentConfig
):
    """
    [백그라운드 작업] AI 에이전트의 ReAct 과정을 스트리밍하고 SSE로 전송 및 DB에 저장합니다.
    
    'SuperVisor'가 'AIMessage(tool_calls)', 'ToolMessage' 등 모든 단계를 반환하므로,
    여기서 메시지 타입별로 분기하여 SSE로 전송합니다.
    """
    
    # --- 1. 변수 초기화 ---
    
    final_ai_response_chunks: List[str] = []
    chat_room_id = config.thread_id 

    try:
        # --- 2. AI 에이전트 스트리밍 및 SSE 전송 ---
        async for message_chunk in super_visor.astream(config):
            
            sse_data = None
            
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

            # 2. ToolMessage: 도구 '실행 결과'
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
        
        return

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
    db: AsyncSession
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, room_id, user_id)
    if db_chat is None:
        yield f"data: [ERROR] Forbidden or Not Found\n\n"
        return

    queue = await sse_manager.connect(room_id)
    try:
        while True:
            message = await queue.get()
            yield message 
            
            print(message)
            if message.startswith("data: "):
                try:
                    data_str = message[len("data: "):-2] 
                    data_json = json.loads(data_str)
                    
                    if data_json.get("type") == "done" or data_json.get("type") == "error":
                        print(f"SSE: 'done' 또는 'error' 수신, {room_id} 연결 종료")
                        break
                except json.JSONDecodeError:
                    if "[ERROR]" in message:
                        print(f"SSE: '[ERROR]' 수신, {room_id} 연결 종료")
                        break

    except asyncio.CancelledError:
        print(f"SSE: Client disconnected from room {room_id}")
    finally:
        sse_manager.disconnect(room_id, queue)

@router.get("/{chat_room_id}/messages")
async def stream_chat_events(
    chat_room_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    generator = sse_generator(chat_room_id, current_user.id, db)
    return StreamingResponse(generator, media_type="text/event-stream")
