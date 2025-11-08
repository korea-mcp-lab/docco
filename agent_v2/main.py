# main.py
"""
LangGraph 기반 멀티 에이전트 시스템
Supervisor → RAG / Sync / Chitchat 라우팅
"""

from typing import TypedDict, Annotated, List
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage
import operator

from agents.supervisor_agent import supervisor_node
from agents.rag_agent import rag_agent_node
from agents.sync_agent import sync_agent_node
from agents.chitchat_agent import chitchat_agent_node

from dotenv import load_dotenv 
load_dotenv() 

# ======================================
# 📦 State 정의
# ======================================
class AgentState(TypedDict):
    """LangGraph State 스키마"""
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

# ======================================
# 🔀 라우팅 함수
# ======================================
def route_to_agent(state: AgentState) -> str:
    """
    Supervisor의 결정에 따라 다음 노드로 라우팅
    """
    next_agent = state.get("next_agent", "chitchat")
    print(f"🔀 [Router] '{next_agent}'로 라우팅")
    
    if next_agent == "rag":
        return "rag"
    elif next_agent == "sync":
        return "sync"
    else:
        return "chitchat"

# ======================================
# 🏗️ 그래프 구성
# ======================================
def create_agent_graph():
    """멀티 에이전트 LangGraph 생성"""
    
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
    
    return workflow.compile()

# ======================================
# 🚀 실행 함수
# ======================================
def run_agent(user_input: str):
    """
    사용자 입력을 받아 에이전트 실행
    
    Args:
        user_input: 사용자 질문
    
    Returns:
        에이전트 응답
    """
    graph = create_agent_graph()
    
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
    
    print(f"\n{'='*60}")
    print(f"🤖 사용자 입력: {user_input}")
    print(f"{'='*60}\n")
    
    result = graph.invoke(initial_state)
    
    # 결과 출력
    print(f"\n{'='*60}")
    print(f"📊 라우팅 정보:")
    print(f"  - 선택된 에이전트: {result.get('next_agent', 'N/A')}")
    print(f"  - 라우팅 이유: {result.get('routing_context', {}).get('reason', 'N/A')}")
    print(f"  - 신뢰도: {result.get('routing_context', {}).get('confidence', 0.0):.2f}")
    print(f"{'='*60}\n")
    
    # 답변 추출
    answer = result.get("answer", "")
    if not answer and result.get("messages"):
        # messages에서 마지막 AI 응답 추출
        for msg in reversed(result["messages"]):
            if hasattr(msg, 'content') and msg.content:
                answer = msg.content
                break
    
    return {
        "answer": answer,
        "agent": result.get("next_agent"),
        "routing_context": result.get("routing_context"),
        "references": result.get("references", []),
        "synced_pages": result.get("synced_pages", []),
    }

# ======================================
# 🧪 테스트 실행
# ======================================
if __name__ == "__main__":
    # 테스트 케이스
    test_queries = [
        "안녕하세요!",
        "최근 회의록에서 논의된 주요 이슈는 뭐야?",
        "지난 스프린트 회고에서 어떤 점을 개선하기로 했어?"
    ]
    
    for query in test_queries:
        result = run_agent(query)
        print(f"✅ 답변: {result['answer'][:200]}...\n")
        
        if result.get("references"):
            print(f"📚 참조 문서: {', '.join(result['references'][:3])}\n")
        
        print("-" * 80 + "\n")