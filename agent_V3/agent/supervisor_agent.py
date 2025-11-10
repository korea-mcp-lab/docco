"""
Supervisor Agent - 최상위 라우팅 및 조율 에이전트
사용자 요청을 분석하고 적절한 전문 에이전트로 라우팅
"""
import os
from typing import Literal, TypedDict, Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain.chat_models.base import init_chat_model
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# State 정의
# ============================================================
class SupervisorState(TypedDict):
    """Supervisor Agent의 상태"""
    messages: Annotated[list, add_messages]
    next_agent: str  # "rag", "mcp_create", "sync", "final"
    routing_context: dict  # 라우팅 정보
    sync_triggered: bool  # 동기화 트리거 여부


# ============================================================
# Supervisor Agent 로직
# ============================================================
SUPERVISOR_PROMPT = """당신은 사용자 요청을 분석하고 적절한 전문 에이전트로 라우팅하는 Supervisor Agent입니다.

**사용 가능한 에이전트:**
1. **rag_agent**: 기존 문서 검색 및 질의응답
   - "지난주 회의 내용 찾아줘"
   - "프로젝트 문서에서 XXX 검색"
   - "이전에 논의한 내용 알려줘"

2. **mcp_create_agent**: 새 문서 생성, 코드 분석, 메시지 전송
   - "회의록 작성해줘"
   - "GitHub 저장소 분석해줘"
   - "Discord에 메시지 보내줘"
   - "기술 회고 작성해줘"

3. **sync_agent**: Notion 동기화
   - "Notion 동기화해줘"
   - "최신 페이지 가져와줘"
   - "동기화 상태 확인해줘"
   - "전체 동기화 실행해줘"

**라우팅 규칙:**
- 기존 문서 검색/조회 → rag_agent
- 새 문서 생성/수정, 외부 도구 사용 → mcp_create_agent
- 동기화 요청 → sync_agent
- 간단한 질문/대화 → final (직접 응답)

**응답 형식:**
다음 중 하나를 반환하세요: "rag_agent", "mcp_create_agent", "sync_agent", "final"
"""


def create_supervisor_agent():
    """Supervisor Agent 그래프 생성"""
    
    # LLM 초기화
    model = init_chat_model(
        os.getenv("OPENAI_MODEL", "gpt-4o"),
        model_provider=os.getenv("MODEL_PROVIDER", "openai")
    )
    
    # 라우팅 분석 노드
    def analyze_request(state: SupervisorState) -> SupervisorState:
        """사용자 요청 분석 및 라우팅"""
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""
        
        # 라우팅 분석
        routing_prompt = f"""{SUPERVISOR_PROMPT}

사용자 요청: {last_message}

이 요청을 처리할 에이전트를 선택하세요: rag_agent, mcp_create_agent, sync_agent, final"""
        
        response = model.invoke([SystemMessage(content=routing_prompt)])
        next_agent = response.content.strip().lower()
        
        # 유효성 검사
        valid_agents = ["rag_agent", "mcp_create_agent", "sync_agent", "final"]
        if next_agent not in valid_agents:
            # 키워드 기반 폴백
            text = last_message.lower()
            if any(k in text for k in ["동기화", "sync", "최신", "가져와"]):
                next_agent = "sync_agent"
            elif any(k in text for k in ["찾아", "검색", "조회", "알려줘"]):
                next_agent = "rag_agent"
            elif any(k in text for k in ["작성", "생성", "만들어", "분석", "보내"]):
                next_agent = "mcp_create_agent"
            else:
                next_agent = "final"
        
        print(f"🎯 Supervisor 라우팅: {last_message[:50]}... → {next_agent}")
        
        return {
            **state,
            "next_agent": next_agent,
            "routing_context": {
                "original_request": last_message,
                "selected_agent": next_agent
            }
        }
    
    # 라우팅 결정 함수
    def route_to_agent(state: SupervisorState) -> Literal["rag_agent", "mcp_create_agent", "sync_agent", "final"]:
        """다음 에이전트 결정"""
        return state["next_agent"]
    
    # 최종 응답 노드
    def final_response(state: SupervisorState) -> SupervisorState:
        """간단한 질문에 직접 응답"""
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""
        
        response = model.invoke([
            SystemMessage(content="당신은 친절한 AI 어시스턴트입니다. 한국어로 답변하세요."),
            HumanMessage(content=last_message)
        ])
        
        return {
            **state,
            "messages": [AIMessage(content=response.content)]
        }
    
    # 그래프 구성
    workflow = StateGraph(SupervisorState)
    
    # 노드 추가
    workflow.add_node("analyze", analyze_request)
    workflow.add_node("final", final_response)
    
    # 엣지 추가
    workflow.add_edge(START, "analyze")
    workflow.add_conditional_edges(
        "analyze",
        route_to_agent,
        {
            "rag_agent": "rag_agent",
            "mcp_create_agent": "mcp_create_agent",
            "sync_agent": "sync_agent",
            "final": "final"
        }
    )
    workflow.add_edge("final", END)
    
    return workflow.compile()


# ============================================================
# 통합 Agent Factory (기존 코드 확장)
# ============================================================
def create_integrated_agent_with_supervisor():
    """
    Supervisor + 전문 에이전트들을 통합한 시스템
    """
    from agent_V3.agent.agent_factory import create_dynamic_agent
    from agent_V3.tool.sync_tools import (
        check_sync_status,
        full_sync_notion,
        incremental_sync_notion,
        auto_sync_after_notion_action
    )
    from agent_V3.tool.notion_search_tools import (
        get_all_notion_pages,
        get_notion_pages_after_date
    )
    
    # Supervisor 그래프
    supervisor = create_supervisor_agent()
    
    # 전문 에이전트들을 함수로 래핑
    async def rag_agent_node(state: SupervisorState) -> SupervisorState:
        """RAG Agent 실행"""
        print("📚 RAG Agent 실행 중...")
        # TODO: RAG 검색 로직 구현
        # 임베딩 DB에서 검색하고 답변 생성
        
        return {
            **state,
            "messages": [AIMessage(content="RAG Agent: 문서 검색 결과입니다. (구현 필요)")],
            "next_agent": "final"
        }
    
    async def mcp_create_agent_node(state: SupervisorState) -> SupervisorState:
        """MCP Create Agent 실행"""
        print("🛠️ MCP Create Agent 실행 중...")
        
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""
        
        # 동적 에이전트 생성 및 실행
        agent, _, routing_info = await create_dynamic_agent(last_message)
        
        inputs = {"messages": [{"role": "user", "content": last_message}]}
        config = {"configurable": {"thread_id": "supervisor_thread"}}
        
        result_messages = []
        async for chunk in agent.astream(inputs, config=config, stream_mode="values"):
            if "messages" in chunk:
                result_messages = chunk["messages"]
        
        # Notion 작업 후 자동 동기화 트리거 확인
        should_sync = "notion" in routing_info.get("contexts", [])
        
        response_content = result_messages[-1].content if result_messages else "작업 완료"
        
        new_state = {
            **state,
            "messages": [AIMessage(content=response_content)],
            "sync_triggered": should_sync,
            "next_agent": "auto_sync" if should_sync else "final"
        }
        
        return new_state
    
    async def sync_agent_node(state: SupervisorState) -> SupervisorState:
        """Sync Agent 실행"""
        print("🔄 Sync Agent 실행 중...")
        
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""
        text = last_message.lower()
        
        # 페이지 검색 요청 감지
        if any(k in text for k in ["전체 페이지", "모든 페이지", "all pages"]):
            result = await get_all_notion_pages()
            if result["success"]:
                pages_list = "\n".join([
                    f"  • {p['title']} ({p['last_edited_time'][:10]})"
                    for p in result["pages"][:20]
                ])
                response = f"""📄 전체 페이지 목록 (총 {result['total_count']}개):

{pages_list}

{'...' if result['total_count'] > 20 else ''}"""
            else:
                response = f"❌ 페이지 조회 실패: {result.get('error', '알 수 없는 오류')}"
        
        elif any(k in text for k in ["최근", "recent", "일주일", "며칠"]):
            # 날짜 추출 시도
            import re
            days_match = re.search(r'(\d+)일', text)
            days = int(days_match.group(1)) if days_match else 7
            
            result = await get_notion_pages_after_date(days_ago=days)
            if result["success"]:
                pages_list = "\n".join([
                    f"  • {p['title']} ({p['last_edited_time'][:10]})"
                    for p in result["pages"][:20]
                ])
                response = f"""📅 {result['filter_date']} 이후 페이지 (총 {result['total_count']}개):

{pages_list}

{'...' if result['total_count'] > 20 else ''}"""
            else:
                response = f"❌ 페이지 조회 실패: {result.get('error', '알 수 없는 오류')}"
        
        # 동기화 타입 결정
        elif "전체" in text or "full" in text:
            result = await full_sync_notion()
        elif "상태" in text or "status" in text:
            result = await check_sync_status()
        else:
            result = await incremental_sync_notion()
        
        # 결과 포맷팅
        if result.get("success"):
            response = f"""✅ 동기화 완료!

📊 결과:
- 새 페이지: {result.get('new_count', 0)}개
- 업데이트: {result.get('updated_count', 0)}개
- 총 임베딩: {result.get('total_embeddings', 0)}개

{result.get('message', '')}"""
        else:
            response = f"❌ 동기화 실패: {result.get('error', '알 수 없는 오류')}"
        
        return {
            **state,
            "messages": [AIMessage(content=response)],
            "next_agent": "final"
        }
    
    async def auto_sync_node(state: SupervisorState) -> SupervisorState:
        """자동 동기화 노드"""
        print("⚡ 자동 동기화 실행 중...")
        
        result = await auto_sync_after_notion_action()
        
        # 기존 메시지에 동기화 결과 추가
        messages = state["messages"]
        last_message = messages[-1].content if messages else ""
        
        sync_info = f"\n\n🔄 자동 동기화: {result.get('new_count', 0)}개 새로 추가, {result.get('updated_count', 0)}개 업데이트됨"
        
        updated_message = AIMessage(content=last_message + sync_info)
        
        return {
            **state,
            "messages": [updated_message],
            "next_agent": "final"
        }
    
    # 통합 그래프 구성
    workflow = StateGraph(SupervisorState)
    
    # 모든 노드 추가
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("rag_agent", rag_agent_node)
    workflow.add_node("mcp_create_agent", mcp_create_agent_node)
    workflow.add_node("sync_agent", sync_agent_node)
    workflow.add_node("auto_sync", auto_sync_node)
    
    # 엣지 구성
    workflow.add_edge(START, "supervisor")
    
    # Supervisor의 조건부 라우팅
    workflow.add_conditional_edges(
        "supervisor",
        lambda s: s["next_agent"],
        {
            "rag_agent": "rag_agent",
            "mcp_create_agent": "mcp_create_agent",
            "sync_agent": "sync_agent",
            "final": END
        }
    )
    
    # 각 에이전트의 후속 처리
    workflow.add_conditional_edges(
        "mcp_create_agent",
        lambda s: s["next_agent"],
        {
            "auto_sync": "auto_sync",
            "final": END
        }
    )
    
    workflow.add_edge("rag_agent", END)
    workflow.add_edge("sync_agent", END)
    workflow.add_edge("auto_sync", END)
    
    return workflow.compile()