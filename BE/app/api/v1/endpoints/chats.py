import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from typing import List
from app.core.auth import get_current_user
from app.db.session import get_db_session, AsyncSessionFactory
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.schemas.response import SuccessResponse
from app.core.graph import super_visor

router = APIRouter()
TAGS = ["Chat"]

# 채팅방 생성
@router.post(
    "/", 
    response_model=SuccessResponse[ChatRoomRead],
    status_code=status.HTTP_201_CREATED, 
    tags=TAGS
)
async def create_chat_room(
    chat_in: ChatRoomCreate,     
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    db_room = await crud_chat.create_chat_room(db=db, chat_in=chat_in, user_id=current_user.id)
    return {"data": db_room}

# 채팅 리스트 조회
@router.get(
    "/list",
    response_model=SuccessResponse[List[ChatRoomRead]],
    tags=TAGS
)
async def list_chat_rooms(
    team_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    rooms = await crud_chat.get_chat_rooms_by_user_and_team(
        db=db, 
        user_id=current_user.id,
        team_id=team_id
    )

    return {"data": rooms}

# 전체 채팅 내역 조회
@router.get(
    "/{chat_room_id}/messages", 
    response_model=SuccessResponse[List[MessageRead]],
    tags=TAGS
)
async def get_chat_messages(
    chat_room_id: int, 
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, current_user.id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")

    messages = await crud_chat.get_messages_by_chatroom(db=db, chat_room_id=chat_room_id)
    return {"data": messages}

# 채팅방 정보 조회
@router.get(
    "/{chat_room_id}/info", 
    response_model=SuccessResponse[ChatRoomRead],
    tags=TAGS
)
async def get_chat_info(
    chat_room_id: int, 
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, current_user.id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")
    return {"data": db_chat}

# 채팅 전송
@router.post("/stream/{chat_room_id}/messages", tags=TAGS)
async def send_chat_and_stream(
    chat_room_id: int, 
    message_in: MessageCreate, 
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, current_user.id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")

    await crud_chat.create_message(
        db=db, 
        message_in=message_in, 
        chat_room_id=chat_room_id, 
        user_id=current_user.id,
        role="user"
    )

    generator = _ai_agent_stream(message_in.content, chat_room_id)

    return StreamingResponse(generator, media_type="text/event-stream")

# 채팅방 삭제
@router.delete(
    "/{chat_room_id}", 
    response_model=SuccessResponse[DeleteSuccessData],
    status_code=status.HTTP_200_OK, 
    tags=TAGS
)
async def delete_chat_room(
    chat_room_id: int, 
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    deleted_chat = await crud_chat.delete_chat_room_and_messages(db=db, chat_room_id=chat_room_id, user_id=current_user.id)
    if deleted_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")
    
    return {"data": {"message": "채팅방이 성공적으로 삭제되었습니다."}}

async def _ai_agent_stream(prompt: str, chat_room_id: int):
    """
    [수정됨] AI의 사고 과정(tool_call, tool_result)과
    최종 답변 생성 과정(message_token)을 모두 SSE로 스트리밍합니다.
    """
    final_answer_content = "" 
    db: AsyncSession | None = None
    
    streamed_message_content = ""

    print(f"[SSE Stream] Start for ChatRoom: {chat_room_id} (Stateless)")

    try:
        db = AsyncSessionFactory()
        input_messages = [HumanMessage(content=prompt)]

        async for last_message in super_visor.astream(input_messages):            
            sse_data = None

            if isinstance(last_message, AIMessage):
                if last_message.tool_calls:
                    tool_call = last_message.tool_calls[0]
                    sse_data = {
                        "type": "tool_call",
                        "tool_name": tool_call.get('name'),
                        "tool_args": tool_call.get('args')
                    }
                    streamed_message_content = "" 
                
                else:
                    new_content = last_message.content[len(streamed_message_content):]

                    if new_content:
                        sse_data = {
                            "type": "message_token", 
                            "content": new_content
                        }
                        streamed_message_content = last_message.content
                        
                    final_answer_content = last_message.content
            
            elif isinstance(last_message, ToolMessage):
                sse_data = {
                    "type": "tool_result",
                    "tool_name": last_message.name,
                    "content": last_message.content
                }
                streamed_message_content = "" 

            if sse_data:
                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.01)

    except Exception as e:
        print(f"[SSE Stream] Error in ChatRoom {chat_room_id}: {e}")
        error_data = {"type": "error", "content": str(e)}
        yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
        if db:
            await db.rollback()
    
    finally:
        print(f"[SSE Stream] End for ChatRoom: {chat_room_id}")
        yield f"data: {json.dumps({'type': 'stream_end', 'status': 'done'})}\n\n"
        
        if final_answer_content and db:
            try:
                ai_message_in = MessageCreate(content=final_answer_content, role="ai")
                await crud_chat.create_message(
                    db=db,
                    message_in=ai_message_in,
                    chat_room_id=chat_room_id,
                    user_id=None,
                    role="ai"
                )
                await db.commit()
                print(f"[SSE Stream] Saved AI message to DB for chat_room {chat_room_id}")
            except Exception as db_e:
                print(f"[SSE Stream] FAILED to save AI message to DB: {db_e}")
                if db: await db.rollback()
        elif not final_answer_content:
             print(f"[SSE Stream] No final AI answer generated, nothing to save to DB.")

        if db:
            await db.close()