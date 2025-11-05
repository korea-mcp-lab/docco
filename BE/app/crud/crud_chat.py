from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List

from app.models.chatrooms import ChatRoom
from app.models.messages import Message
from app.schemas.chatrooms import ChatRoomCreate, MessageCreate

async def create_chat_room(db: AsyncSession, chat_in: ChatRoomCreate, user_id: int) -> ChatRoom:
    db_chat_room = ChatRoom(
        title=chat_in.title, 
        user_id=user_id, 
        team_id=chat_in.team_id
    )
    db.add(db_chat_room)
    await db.commit()
    await db.refresh(db_chat_room)
    return db_chat_room

async def get_chat_rooms_by_user_and_team(db: AsyncSession, user_id: int, team_id: int) -> List[ChatRoom]:
    stmt = select(ChatRoom).where(ChatRoom.user_id == user_id, ChatRoom.team_id == team_id).order_by(ChatRoom.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()

async def get_chat_room_by_owner(db: AsyncSession, chat_room_id: int, user_id: int) -> ChatRoom | None:
    db_chat = await db.get(ChatRoom, chat_room_id)
    if db_chat and db_chat.user_id == user_id:
        return db_chat
    return None

async def delete_chat_room_and_messages(db: AsyncSession, chat_room_id: int, user_id: int) -> ChatRoom | None:
    db_chat = await get_chat_room_by_owner(db, chat_room_id, user_id)
    if db_chat is None:
        return None

    stmt = select(Message).where(Message.chat_room_id == chat_room_id)
    res = await db.execute(stmt)
    msgs = res.scalars().all()
    for m in msgs:
        await db.delete(m)
    
    await db.delete(db_chat)
    await db.commit()
    return db_chat

async def get_messages_by_chatroom(db: AsyncSession, chat_room_id: int) -> List[Message]:
    stmt = select(Message).where(Message.chat_room_id == chat_room_id).order_by(Message.created_at.asc())
    result = await db.execute(stmt)
    return result.scalars().all()

async def create_user_message(db: AsyncSession, message_in: MessageCreate, chat_room_id: int, user_id: int) -> Message:
    db_msg = Message(
        chat_room_id=chat_room_id, 
        user_id=user_id, 
        content=message_in.content, 
        role="user"
    )
    db.add(db_msg)
    await db.commit()
    await db.refresh(db_msg)
    return db_msg

async def create_ai_message(db: AsyncSession, content: str, chat_room_id: int) -> Message:
    ai_msg = Message(
        chat_room_id=chat_room_id, 
        role="ai", 
        user_id=None,
        content=content
    )
    db.add(ai_msg)
    await db.commit()
    await db.refresh(ai_msg)
    return ai_msg