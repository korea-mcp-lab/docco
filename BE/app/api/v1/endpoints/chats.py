import asyncio
from app.models.tokens import TokenSource
from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage
from typing import List
from app.core.auth import get_current_user
from app.db.session import get_db_session
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.core.sse_manager import sse_manager
from app.schemas.response import SuccessResponse
from app.core.graph import super_visor, AgentConfig 
from langchain_core.messages import HumanMessage, BaseMessage
from app.crud import crud_token

router = APIRouter()
TAGS = ["Chat"]

async def process_and_broadcast_message(
    config: AgentConfig
):
    full_response_content = []

    try:
        async for message_chunk in super_visor.astream(config):
            if isinstance(message_chunk, BaseMessage) and message_chunk.content:
                content = str(message_chunk.content)
                full_response_content.append(content)
                
                await sse_manager.broadcast(config.thread_id, f"data: {content}\n\n")

        await sse_manager.broadcast(config.thread_id, "data: [DONE]\n\n")

        async for db in get_db_session():
            try:
                final_content = "".join(full_response_content)
                ai_message_in = MessageCreate(content=final_content)
                
                await crud_chat.create_message(
                    db=db,
                    message_in=ai_message_in,
                    chat_room_id=config.thread_id,
                    user_id=config.user_id,
                    role="ai"
                )
                await db.commit()
            except Exception as e:
                print(f"AI 응답 DB 저장 실패: {e}")
                await db.rollback()

    except Exception as e:
        print(f"Agent 스트리밍 오류: {e}")
        await sse_manager.broadcast(config.thread_id, f"data: [ERROR] {str(e)}\n\n")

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
            if message == "data: [DONE]\n\n" or "[ERROR]" in message:
                break
    except asyncio.CancelledError:
        print(f"SSE: Client disconnected from room {room_id}")
    finally:
        sse_manager.disconnect(room_id, queue)

@router.get("/stream/{chat_room_id}/messages", tags=TAGS)
async def stream_chat_events(
    chat_room_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    generator = sse_generator(chat_room_id, current_user.id, db)
    return StreamingResponse(generator, media_type="text/event-stream")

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
@router.post(
    "/post/{chat_room_id}/messages",
    response_model=SuccessResponse[None],
    status_code=status.HTTP_201_CREATED, 
    tags=TAGS
)
async def send_message(
    chat_room_id: int,
    message_in: MessageCreate, 
    background_tasks: BackgroundTasks,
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
    
    api_tokens_dict: Dict[TokenSource, str] = await crud_token.get_tokens_by_team(
        db=db, 
        team_id=db_chat.team_id
    )

    agent_config = AgentConfig(
        messages=[HumanMessage(content=message_in.content)],
        thread_id=chat_room_id, 
        user_id=current_user.id,
        team_id=db_chat.team_id,
        api_tokens=api_tokens_dict 
    )

    background_tasks.add_task(
        process_and_broadcast_message, 
        agent_config,
    )

    return {"status": "SUCCESS"}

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

