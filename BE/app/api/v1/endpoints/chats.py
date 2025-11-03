from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
import asyncio
import json

from app.db.session import get_db_session, AsyncSessionFactory
from app.models.chatrooms import ChatRoom
from app.models.messages import Message
from app.schemas.chatrooms import ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate

router = APIRouter()
TAGS = ["Chat"]

@router.post(
    "/", 
    response_model=ChatRoomRead,
    status_code=status.HTTP_201_CREATED, 
    tags=TAGS
)
async def create_chat_room(
    chat_in: ChatRoomCreate,    
    db: AsyncSession = Depends(get_db_session)
):
    db_chat_room = ChatRoom(
        title=chat_in.title, 
        user_id=chat_in.user_id, 
        team_id=chat_in.team_id
    )
    
    db.add(db_chat_room)
    await db.commit()
    await db.refresh(db_chat_room)
    return db_chat_room

@router.get(
    "/list", 
    response_model=List[ChatRoomRead], 
    tags=TAGS
)
async def list_chat_rooms(db: AsyncSession = Depends(get_db_session)):
    stmt = select(ChatRoom).order_by(ChatRoom.created_at.desc())
    result = await db.execute(stmt)
    chat_rooms = result.scalars().all()
    return chat_rooms


@router.get(
    "/{chat_room_id}", 
    response_model=List[MessageRead], 
    tags=TAGS
)
async def get_chat_messages(chat_room_id: int, db: AsyncSession = Depends(get_db_session)):
    db_chat = await db.get(ChatRoom, chat_room_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다.")

    stmt = select(Message).where(Message.chat_room_id == chat_room_id).order_by(Message.created_at.asc())
    result = await db.execute(stmt)
    messages = result.scalars().all()
    return messages


@router.get(
    "/{chat_room_id}/info", 
    response_model=ChatRoomRead,
    tags=TAGS
)
async def get_chat_info(chat_room_id: int, db: AsyncSession = Depends(get_db_session)):
    db_chat = await db.get(ChatRoom, chat_room_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다.")
    return db_chat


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
            ai_msg = Message(chat_room_id=chat_room_id, role="ai", user_id=None, content=final_text)
            session.add(ai_msg)
            await session.commit()
    except Exception:
        pass


@router.post("/{chat_room_id}", tags=TAGS)
async def send_chat_and_stream(
    chat_room_id: int, 
    message_in: MessageCreate, 
    db: AsyncSession = Depends(get_db_session)
):        
    db_chat = await db.get(ChatRoom, chat_room_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다.")

    db_msg = Message(
        chat_room_id=chat_room_id, 
        user_id=message_in.user_id, 
        content=message_in.content, 
        role="user"
    )
    
    db.add(db_msg)
    await db.commit()
    await db.refresh(db_msg)

    generator = _ai_agent_stream(message_in.content, chat_room_id)
    return StreamingResponse(generator, media_type="text/event-stream")


@router.delete("/{chat_room_id}", status_code=status.HTTP_204_NO_CONTENT, tags=TAGS)
async def delete_chat_room(chat_room_id: int, db: AsyncSession = Depends(get_db_session)):
    db_chat = await db.get(ChatRoom, chat_room_id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없습니다.")

    stmt = select(Message).where(Message.chat_room_id == chat_room_id)
    res = await db.execute(stmt)
    msgs = res.scalars().all()
    for m in msgs:
        await db.delete(m)

    await db.delete(db_chat)
    await db.commit()
    return