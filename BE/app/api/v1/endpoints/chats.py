from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import asyncio
import json

from app.db.session import get_db_session, AsyncSessionFactory
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.schemas.response import SuccessResponse

router = APIRouter()
TAGS = ["Chat"]

@router.post(
    "/", 
    response_model=SuccessResponse[ChatRoomRead],
    status_code=status.HTTP_201_CREATED, 
    tags=TAGS
)
async def create_chat_room(
    chat_in: ChatRoomCreate,     
    db: AsyncSession = Depends(get_db_session)
):
    db_room = await crud_chat.create_chat_room(db=db, chat_in=chat_in)
    return {"data": db_room}

@router.get(
    "/list", 
    response_model=SuccessResponse[List[ChatRoomRead]],
    tags=TAGS
)
async def list_chat_rooms(
    user_id: int, 
    db: AsyncSession = Depends(get_db_session)
):
    rooms = await crud_chat.get_chat_rooms_by_user(db=db, user_id=user_id)
    return {"data": rooms}


@router.get(
    "/{chat_room_id}", 
    response_model=SuccessResponse[List[MessageRead]],
    tags=TAGS
)
async def get_chat_messages(
    chat_room_id: int, 
    user_id: int, 
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, user_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")

    messages = await crud_chat.get_messages_by_chatroom(db=db, chat_room_id=chat_room_id)
    return {"data": messages}


@router.get(
    "/{chat_room_id}/info", 
    response_model=SuccessResponse[ChatRoomRead],
    tags=TAGS
)
async def get_chat_info(
    chat_room_id: int, 
    user_id: int, 
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, user_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")
    return {"data": db_chat}


async def _ai_agent_stream(prompt: str, chat_room_id: int):
    words = prompt.split()
    assembled = []
    for i, w in enumerate(words, start=1):
        assembled.append(w)
        chunk = " ".join(assembled[-min(6, len(assembled)):])
        payload = {"text": chunk, "progress": i / max(1, len(words))}
        yield f"data: {json.dumps(payload)}\n\n"
        await asyncio.sleep(0.05)

    final_text = " ".join(words)
    final = {"text": final_text, "done": True}
    yield f"data: {json.dumps(final)}\n\n"

    try:
        async with AsyncSessionFactory() as session:
            await crud_chat.create_ai_message(
                db=session, content=final_text, chat_room_id=chat_room_id
            )
    except Exception as e:
        print(f"AI 메시지 저장 실패: {e}")
        pass


@router.post("/{chat_room_id}", tags=TAGS)
async def send_chat_and_stream(
    chat_room_id: int, 
    message_in: MessageCreate, 
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, message_in.user_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")

    await crud_chat.create_user_message(
        db=db, message_in=message_in, chat_room_id=chat_room_id
    )

    generator = _ai_agent_stream(message_in.content, chat_room_id)
    return StreamingResponse(generator, media_type="text/event-stream")


@router.delete(
    "/{chat_room_id}", 
    response_model=SuccessResponse[DeleteSuccessData],
    status_code=status.HTTP_200_OK, 
    tags=TAGS
)
async def delete_chat_room(
    chat_room_id: int, 
    user_id: int, 
    db: AsyncSession = Depends(get_db_session)
):
    deleted_chat = await crud_chat.delete_chat_room_and_messages(
        db=db, chat_room_id=chat_room_id, user_id=user_id
    )
    if deleted_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")
    
    return {"data": {"message": "채팅방이 성공적으로 삭제되었습니다."}}