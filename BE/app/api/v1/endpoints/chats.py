from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import json
from app.core.auth import get_current_user
import json
import asyncio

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

    await crud_chat.create_user_message(
        db=db, 
        message_in=message_in, 
        chat_room_id=chat_room_id, 
        user_id=current_user.id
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
    [더미 데이터] LangGraph 에이전트 대신 상수 문자열을 스트리밍하고,
    최종 답변만 DB에 저장합니다.
    """
    
    # --- 1. 더미 데이터 정의 ---
    DUMMY_THOUGHTS = [
        "생각 중...",
        f"'{prompt}'에 대해 툴 검색 중...",
        "정보 조합 중..."
    ]
    DUMMY_FINAL_RESPONSE = f"안녕하세요, '{prompt}'에 대한 더미 응답입니다."

    final_text = "" # 최종 답변을 저장할 변수

    try:
        # --- 2. "사고 과정" SSE로 스트리밍 ---
        for thought in DUMMY_THOUGHTS:
            # 'debug' 키로 사고 과정 전송
            yield f"data: {json.dumps({'debug': thought})}\n\n"
            await asyncio.sleep(0.5) # 0.5초 대기

        # --- 3. "최종 답변" SSE로 스트리밍 ---
        final_text = DUMMY_FINAL_RESPONSE # 최종 답변 변수 할당
        payload = {"text": final_text, "progress": 1.0}
        yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.1) # 마지막 전송을 위한 짧은 대기

    except Exception as e:
        # (스트리밍 중 에러 발생 시 - 예: 클라이언트 연결 끊김)
        print(f"Dummy streaming error: {e}")
        yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    finally:
        # --- 4. "최종 답변"을 MySQL에 저장 (항상 실행) ---
        
        # 'final_text'가 DUMMY_FINAL_RESPONSE로 채워졌는지 확인
        if final_text:
            async with AsyncSessionFactory() as session:
                try:
                    # 'final_text' (최종 응답)를 DB에 저장
                    await crud_chat.create_ai_message(
                        db=session, content=final_text, chat_room_id=chat_room_id
                    )
                    await session.commit() # AI 메시지 저장 트랜잭션 커밋
                    print("Dummy AI message saved successfully to DB.")
                except Exception as e:
                    await session.rollback()
                    print(f"Error saving Dummy AI message to DB: {e}")
        else:
            print("No final dummy text to save.")

        # --- 5. 프론트에 스트리밍 종료 신호 전송 ---
        yield f"data: {json.dumps({'done': True})}\n\n"