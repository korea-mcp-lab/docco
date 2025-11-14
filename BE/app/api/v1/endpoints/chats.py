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
from langchain_core.messages import HumanMessage, BaseMessage, AIMessage, ToolMessage
from app.crud import crud_token
import json

router = APIRouter()
TAGS = ["Chat"]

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


# ===================================================================================
# Supervisor Agent 직접 호출 엔드포인트 (테스트 및 통합용)
# ===================================================================================
# 새로 만든 agent_v4_graph에서 컴파일된 app을 가져옵니다.
from app.core.agent_v4_graph import agent_v4_app
from pydantic import BaseModel

class SupervisorRequest(BaseModel):
    message: str
    team_id: str

@router.post("/invoke/supervisor", tags=["Agent"])
async def invoke_supervisor_agent(
    request: SupervisorRequest,
    # current_user = Depends(get_current_user), # 인증 비활성화
):
    """
    [Agent_V4] Supervisor Agent를 직접 호출하여 다음 행동을 결정하게 합니다. (SSE 스트리밍 없음)
    
    - **message**: 사용자가 입력한 메시지
    - **team_id**: 현재 사용자가 속한 팀 ID
    """
    # LangGraph state 객체 생성
    state = {
        "messages": [HumanMessage(content=request.message)],
        "team_id": request.team_id,
        "user_id": 999, # 테스트용 하드코딩 ID
        "api_tokens": {}, # TODO: 토큰 정보 필요시 crud에서 조회하여 추가
    }
    
    try:
        # Checkpointer를 위한 config 객체 생성
        config = {
            "configurable": {
                "thread_id": "test-thread-123", # 임시 테스트용 thread_id
            }
        }
        
        # agent_v4_app.ainvoke 호출 시 state와 config를 함께 전달
        final_state = await agent_v4_app.ainvoke(state, config=config)
        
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

