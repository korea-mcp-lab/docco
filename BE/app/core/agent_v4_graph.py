from typing import List, Dict, Any, TypedDict, Optional, Sequence
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from langchain.output_parsers import PydanticOutputParser
from app.core.config import settings
import asyncio
from langgraph.checkpoint.memory import MemorySaver
from app.models.tokens import TokenSource
from app.core.agents.sync_utils.embeddings_pinecone import search_similar
from app.core.agents.rag_agent import rag_agent_tool
from app.core.agents.sync_agent import sync_notion_to_database

# ===================================================================================
# 1. 상태 정의 (State Definition)
# ===================================================================================
class AgentState(TypedDict):
    messages: Sequence[BaseMessage]
    team_id: int
    user_id: int
    next_agent: str
    api_tokens: Dict[TokenSource, str]
    routing_context: Dict[str, Any]

# ===================================================================================
# 2. LLM 및 파서, 도구 정의
# ===================================================================================
_llm = None

def get_llm_client(streaming: bool = False):
    # 이 함수는 이 파일 내에서만 사용되므로, 전역 변수 관리가 간단해집니다.
    # 필요에 따라 스트리밍 옵션을 조절하여 LLM 클라이언트를 생성할 수 있습니다.
    return ChatOpenAI(
        model_name=settings.OPENAI_MODEL, 
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
        openai_api_base=settings.OPENAI_API_BASE,
        streaming=streaming
    )

class SupervisorDecision(BaseModel):
    next_agent: str = Field(..., description="라우팅할 다음 에이전트 이름: rag, sync, chitchat 중 하나")
    reason: str = Field(..., description="선택 이유 요약")
    confidence: float = Field(default=0.5, description="분류 확신도 (0.0~1.0)")

parser = PydanticOutputParser(pydantic_object=SupervisorDecision)

SUPERVISOR_PROMPT_TEMPLATE = """
당신은 사용자 요청을 분석하여 아래 세 가지 중 어디로 보낼지 결정하는 Supervisor Agent입니다.
선택지는 다음과 같습니다:
1. "rag"  → 기존 문서에서 답변 가능한 질문 (회의록, 기술 문서, 프로젝트 관련)
2. "sync" → 노션 등의 데이터 '동기화' 또는 '업데이트' 관련 요청
3. "chitchat" → 문서나 프로젝트와 무관한 일반 대화 (인사, 농담 등)
{format_instructions}
사용자 요청: {user_input}
"""

prompt = ChatPromptTemplate.from_template(
    template=SUPERVISOR_PROMPT_TEMPLATE,
    partial_variables={"format_instructions": parser.get_format_instructions()},
)

# ===================================================================================
# 3. 노드 정의 (Node Definitions)
# ===================================================================================

async def supervisor_node(state: AgentState) -> Dict[str, Any]:
    """사용자 요청을 분석하여 다음 에이전트를 결정합니다."""
    print("--- SUPERVISOR (Agent_V4) ---")
    user_msg = state["messages"][-1].content
    team_id = state.get("team_id")
    
    if not team_id:
        raise ValueError("team_id가 state에 없습니다.")

    # 1. 동기화 키워드 체크
    sync_keywords = ["동기화", "업데이트", "최신화", "갱신", "새로고침", "싱크", "sync"]
    if any(keyword in user_msg.lower() for keyword in sync_keywords):
        return {"next_agent": "sync", "routing_context": {"reason": "동기화 키워드 감지"}}

    # 2. 유사도 기반 RAG 판단 (유사도 기준 상향 조정)
    try:
        search_results = await search_similar(user_msg, team_id=team_id, top_k=1)
        if search_results and search_results.get("matches", []) and search_results.get("matches")[0]["score"] >= 0.7:
             return {"next_agent": "rag", "routing_context": {"reason": "유사 문서 발견"}}
    except Exception as e:
        print(f"유사도 검색 실패: {e}")
        pass # 검색 실패 시 LLM 기반으로 넘어감

    # 3. LLM 기반 분류
    llm_client = get_llm_client()
    chain = prompt | llm_client | parser
    decision = await chain.ainvoke({"user_input": user_msg})
    
    return {"next_agent": decision.next_agent, "routing_context": decision.dict()}

async def chitchat_node(state: AgentState) -> Dict[str, Any]:
    """일반 대화 응답을 생성합니다."""
    print("--- CHITCHAT (Agent_V4) ---")
    llm_client = get_llm_client(streaming=True)
    response = await llm_client.ainvoke(state["messages"])
    return {"messages": [response]}

async def rag_node(state: AgentState) -> Dict[str, Any]:
    """RAG 에이전트를 호출하여 문서 기반의 답변을 생성합니다."""
    print("--- RAG (Agent_V4) ---")
    user_input = state["messages"][-1].content
    # LangChain 도구의 표준 호출 방식(.ainvoke)으로 수정
    response_content = await rag_agent_tool.ainvoke({"user_question": user_input})
    return {"messages": [AIMessage(content=response_content)]}

async def sync_node(state: AgentState) -> Dict[str, Any]:
    """Notion 동기화 에이전트를 호출합니다."""
    print("--- SYNC (Agent_V4) ---")
    run_config = {
        "configurable": {
            "user_id": state["user_id"],
            "team_id": state["team_id"],
            "api_tokens": state["api_tokens"]
        }
    }
    response_content = await sync_notion_to_database.ainvoke(
        input="sync notion to database",
        config=run_config
    )
    return {"messages": [AIMessage(content=str(response_content))]}

# ===================================================================================
# 4. 그래프 구성 (Graph Construction)
# ===================================================================================

workflow = StateGraph(AgentState)

# 노드 추가
workflow.add_node("supervisor", supervisor_node)
workflow.add_node("chitchat", chitchat_node)
workflow.add_node("rag", rag_node)
workflow.add_node("sync", sync_node)

# 엣지(연결) 정의
workflow.set_entry_point("supervisor")

def route_after_supervisor(state: AgentState) -> str:
    """Supervisor의 결정에 따라 다음 노드를 결정합니다."""
    print(f"--- ROUTING (Agent_V4): {state['next_agent']} ---")
    return state["next_agent"]

# 조건부 엣지
workflow.add_conditional_edges(
    "supervisor",
    route_after_supervisor,
    {
        "rag": "rag",
        "sync": "sync",
        "chitchat": "chitchat"
    }
)

workflow.add_edge("chitchat", END)
workflow.add_edge("rag", END)
workflow.add_edge("sync", END)

# 그래프 컴파일
agent_v4_app = workflow.compile(checkpointer=MemorySaver())
