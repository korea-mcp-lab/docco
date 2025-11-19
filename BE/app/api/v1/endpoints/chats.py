from app.models.tokens import TokenSource
from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage
from typing import List
from app.core.auth import get_current_user
from app.db.session import get_db_session
from app.crud import crud_chat
from app.schemas.chatrooms import (
    ChatRoomCreate, ChatRoomRead, MessageRead, MessageCreate, DeleteSuccessData
)
from app.schemas.response import SuccessResponse
from app.core.graph import super_visor, AgentConfig 
from langchain_core.messages import HumanMessage
from app.crud import crud_token
from app.api.v1.endpoints.streaming import process_and_broadcast_message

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


# ===================================================================================
# Supervisor Agent 직접 호출 엔드포인트 (테스트 및 통합용)
# ===================================================================================
# 새로 만든 agent_v4_graph에서 컴파일된 app을 가져옵니다.
from pydantic import BaseModel

class SupervisorRequest(BaseModel):
    message: str
    team_id: int

@router.post("/invoke/supervisor", tags=["Agent"])
async def invoke_supervisor_agent(
    request: SupervisorRequest,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """
    - **message**: 사용자가 입력한 메시지
    - **team_id**: 현재 사용자가 속한 팀 ID
    """
    # 팀의 모든 토큰 조회
    api_tokens_dict: Dict[TokenSource, str] = await crud_token.get_tokens_by_team(
        db=db, 
        team_id=request.team_id
    )
    
    # LangGraph state 객체 생성
    state = {
        "messages": [HumanMessage(content=request.message)],
        "team_id": request.team_id,
        "user_id": current_user.id,
        "api_tokens": api_tokens_dict,
    }
    
    try:
        agent_config = AgentConfig(
            messages=[HumanMessage(content=request.message)],
            thread_id=1,
            user_id=current_user.id,
            team_id=request.team_id,
            api_tokens=api_tokens_dict
        )

        final_state = await super_visor.ainvoke(agent_config)

        # 최종 상태에서 필요한 정보만 추출하여 반환
        response_data = {
            "next_agent": final_state.get("next_agent"),
            "routing_context": final_state.get("routing_context"),
            "final_message": final_state["messages"][-1].content if final_state.get("messages") else None
        }

        return {"data": response_data}

    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        print(f"❌ Supervisor Agent (V4) invocation failed: {e}")
        raise HTTPException(status_code=500, detail=f"에이전트 호출 중 오류 발생: {str(e)}")

