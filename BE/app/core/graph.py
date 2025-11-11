from typing import TypedDict, Annotated, List, Dict, Any
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage
import operator

from app.core.agents.supervisor_agent import supervisor_node
from app.core.agents.rag_agent import rag_agent_node
from app.core.agents.sync_agent import sync_agent_node
from app.core.agents.chitchat_agent import chitchat_agent_node
from app.core.config import get_setting


settings = get_setting()

class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], operator.add]
    next_agent: str  # supervisor가 결정한 다음 에이전트
    routing_context: dict  # 라우팅 이유, 신뢰도 등
    sync_triggered: bool  # 동기화 트리거 여부
    answer: str  # 최종 답변
    query: str  # 사용자 질문
    references: List[str]  # RAG 참조 문서
    synced_pages: List[dict]  # 동기화된 페이지 목록
    failed_pages: List[str]  # 동기화 실패 페이지
    last_synced_at: str  # 마지막 동기화 시간
    
async def route_to_agent(state: AgentState) -> str:
    """
    Supervisor의 결정에 따라 다음 노드로 라우팅
    (API 환경에서는 print 대신 logging 사용을 권장합니다)
    """
    next_agent = state.get("next_agent", "chitchat")
    print(f"🔀 [Router] '{next_agent}'로 라우팅")
    
    if next_agent == "rag":
        return "rag"
    elif next_agent == "sync":
        return "sync"
    else:
        return "chitchat"

def create_agent_graph():
    """멀티 에이전트 LangGraph 생성 (컴파일 전)"""
    
    workflow = StateGraph(AgentState)
    
    # 노드 추가
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("rag", rag_agent_node)
    workflow.add_node("sync", sync_agent_node)
    workflow.add_node("chitchat", chitchat_agent_node)
    
    # 엣지 구성
    workflow.set_entry_point("supervisor")
    
    # Supervisor → 각 에이전트로 조건부 라우팅
    workflow.add_conditional_edges(
        "supervisor",
        route_to_agent,
        {
            "rag": "rag",
            "sync": "sync",
            "chitchat": "chitchat",
        }
    )
    
    # 각 에이전트 → END
    workflow.add_edge("rag", END)
    workflow.add_edge("sync", END)
    workflow.add_edge("chitchat", END)
    
    # 그래프 컴파일
    return workflow.compile()

try:
    print("🚀 에이전트 그래프 컴파일 중...")
    compiled_graph = create_agent_graph()
    print("✅ 에이전트 그래프 컴파일 완료.")
except Exception as e:
    compiled_graph = None
    
async def run_agent_graph(user_input: str) -> Dict[str, Any]:
    
    """
    미리 컴파일된 그래프를 사용하여 에이전트 실행
    
    Args:
        user_input: 사용자 질문
    
    Returns:
        API 응답에 적합한 dict
    """
    
    if compiled_graph is None:
        return {"error": "그래프가 성공적으로 컴파일되지 않았습니다."}

    # AgentState의 필수 필드를 포함하여 초기 상태 구성
    initial_state = {
        "messages": [HumanMessage(content=user_input)],
        "next_agent": "",
        "routing_context": {},
        "sync_triggered": False,
        "answer": "",
        "query": user_input,
        "references": [],
        "synced_pages": [],
        "failed_pages": [],
        "last_synced_at": ""
    }
    
    # 그래프 실행
    result = await compiled_graph.ainvoke(initial_state)
    
    # 답변 추출
    answer = result.get("answer", "")
    if not answer and result.get("messages"):
        # messages에서 마지막 AI 응답 추출
        for msg in reversed(result["messages"]):
            if hasattr(msg, 'content') and msg.content:
                answer = msg.content
                break
    
    # API가 반환할 최종 결과
    return {
        "answer": answer,
        "agent": result.get("next_agent"),
        "routing_context": result.get("routing_context"),
        "references": result.get("references", []),
        "synced_pages": result.get("synced_pages", []),
    }