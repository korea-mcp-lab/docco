from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage
from typing import List
from app.core.auth import get_current_user
from app.core.graph import compiled_graph, AgentState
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
    LangGraph 에이전트 비동기 스트리밍(사고 과정 포함) 및 DB 저장
    """
    
    final_text = "" # 최종 답변을 저장할 변수
    final_references = [] # 최종 참조를 저장할 변수
    final_state_chunk = None # 마지막 노드의 청크를 저장할 변수

    try:
        print("🤖 [Stream] 에이전트 스트림 실행 시작...")
        
        # 1. initial_state 정의
        initial_state: AgentState = {
            "messages": [HumanMessage(content=prompt)],
            "next_agent": "", "routing_context": {}, "sync_triggered": False,
            "answer": "", "query": prompt, "references": [],
            "synced_pages": [], "failed_pages": [], "last_synced_at": ""
        }

        # 2. (수정) 'ainvoke' 대신 'astream'을 사용하여 그래프 스트림 반복
        async for chunk in compiled_graph.astream(initial_state):
            # chunk 예시: {"supervisor": {"next_agent": "rag", ...}}
            # chunk 예시: {"rag": {"answer": "...", ...}}

            if "__end__" in chunk: # 스트림 종료
                break
            
            node_name, node_output = next(iter(chunk.items()))
            
            # 3. "사고 과정" SSE로 전송
            if node_name == "supervisor":
                next_agent = node_output.get("next_agent", "...")
                reason = node_output.get("routing_context", {}).get("reason", "...")
                sse_data = {
                    "debug": f"🧠 Supervisor 결정: '{next_agent}'로 라우팅 (이유: {reason})"
                }
                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
            
            elif node_name == "rag":
                sse_data = {"debug": "📚 RAG 에이전트가 문서를 검색하고 답변을 생성합니다..."}
                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
                final_state_chunk = node_output # 최종 답변 청크 저장
            
            elif node_name == "sync":
                sse_data = {"debug": "🔄 Sync 에이전트가 데이터 동기화를 시작합니다..."}
                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
                final_state_chunk = node_output

            elif node_name == "chitchat":
                sse_data = {"debug": "💬 Chitchat 에이전트가 일상 대화 응답을 생성합니다..."}
                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"
                final_state_chunk = node_output
        
        print("🤖 [Stream] 에이전트 스트림 실행 완료.")

        # 4. 최종 결과 추출
        if final_state_chunk:
            final_text = final_state_chunk.get("answer", "죄송합니다, 답변을 생성하지 못했습니다.")
            final_references = final_state_chunk.get("references", [])
        else:
            final_text = "죄송합니다. 에이전트가 최종 답변을 생성하지 못했습니다."
            final_references = []
            
        # 5. "최종 답변" SSE로 스트리밍 
        payload = {
            "text": final_text, 
            "progress": 1.0, 
            "references": final_references 
        }
        yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        await asyncio.sleep(0.1)

    except Exception as e:
        print(f"❌ Streaming/Agent error: {e}")
        error_payload = {"error": f"에이전트 실행 중 오류 발생: {str(e)}"}
        yield f"data: {json.dumps(error_payload, ensure_ascii=False)}\n\n"
        final_text = "" 
    
    finally:
        # 6. DB 저장 로직 (변경 없음)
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

        # 7. 스트림 종료 (변경 없음)
        yield f"data: {json.dumps({'done': True})}\n\n"