from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.auth import get_current_user
from app.core.graph import run_agent_graph
import json
import asyncio

from app.db.session import get_db_session
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.schemas.response import SuccessResponse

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

    generator = _ai_agent_stream(message_in.content, chat_room_id, db)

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

async def _ai_agent_stream(prompt: str, chat_room_id: int, db: AsyncSession):
    """
    LangGraph 에이전트 비동기 스트리밍 및 DB 저장
    """
    
    final_text = "" # 최종 답변을 저장할 변수

    try:
        # 1️⃣ (수정) 'await'를 사용하여 비동기 함수를 '실행'하고 결과를 기다립니다.
        print("🤖 [Stream] 에이전트 그래프 실행 시작...")
        result = await run_agent_graph(prompt) 
        print("🤖 [Stream] 에이전트 그래프 실행 완료.")

        # 2️⃣ 그래프 실행 결과에서 답변 추출
        final_text = result.get("answer", "죄송합니다, 답변을 생성하지 못했습니다.")
        references = result.get("references", [])
        
        # 3️⃣ "최종 답변" SSE로 스트리밍 
        payload = {
            "text": final_text, 
            "progress": 1.0, 
            "references": references 
        }
        yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.1)

    except Exception as e:
        print(f"❌ Streaming/Agent error: {e}")
        error_payload = {"error": f"에이전트 실행 중 오류 발생: {str(e)}"}
        yield f"data: {json.dumps(error_payload, ensure_ascii=False)}\n\n"
        final_text = "" 
    
    finally:
        if final_text:
            try:
                await crud_chat.create_ai_message(
                    db=db, content=final_text, chat_room_id=chat_room_id
                )
                print("✅ [Stream] AI 메시지 세션에 추가 완료.")
            except Exception as e:
                print(f"❌ [Stream] DB 저장 실패: {e}")
                yield f"data: {json.dumps({'error': f'DB 저장 실패: {e}'})}\n\n"
        else:
            print("⚠️ [Stream] 저장할 최종 답변 없음.")

        yield f"data: {json.dumps({'done': True})}\n\n"