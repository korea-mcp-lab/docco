from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import json
from app.core.auth import get_current_user

from app.db.session import get_db_session, AsyncSessionFactory
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.schemas.response import SuccessResponse
from app.agent_factory import create_dynamic_agent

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


@router.get(
    "/{chat_room_id}", 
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


async def _ai_agent_stream(prompt: str, chat_room_id: int):
    # 1️⃣ LangGraph Agent 생성
    agent, _, routing = await create_dynamic_agent(prompt)
    print(f"Context Routing: {routing}")

    # 2️⃣ Agent 실행 (스트림 모드)
    inputs = {"messages": [{"role": "user", "content": prompt}]}
    config = {
        "configurable": {"thread_id": str(chat_room_id)},
        "recursion_limit": 50
    }

    try:
        async for chunk in agent.astream(inputs, config=config, stream_mode="updates"):
            if "messages" in chunk:
                msg = chunk["messages"][-1].content
                payload = {"text": msg, "progress": 1.0}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            else:
                yield f"data: {json.dumps({'debug': str(chunk)})}\n\n"

        final_text = msg if "msg" in locals() else ""
        async with AsyncSessionFactory() as session:
            await crud_chat.create_ai_message(
                db=session, content=final_text, chat_room_id=chat_room_id
            )

        yield f"data: {json.dumps({'done': True})}\n\n"

    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


@router.post("/{chat_room_id}", tags=TAGS)
async def send_chat_and_stream(
    chat_room_id: int, 
    message_in: MessageCreate, 
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    db_chat = await crud_chat.get_chat_room_by_owner(db, chat_room_id, current_user.id)
    if db_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")

    await crud_chat.create_user_message(db=db, message_in=message_in, chat_room_id=chat_room_id, user_id=current_user.id)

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
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    deleted_chat = await crud_chat.delete_chat_room_and_messages(db=db, chat_room_id=chat_room_id, user_id=current_user.id)
    if deleted_chat is None:
        raise HTTPException(status_code=404, detail="채팅방을 찾을 수 없거나 소유자가 아닙니다.")
    
    return {"data": {"message": "채팅방이 성공적으로 삭제되었습니다."}}