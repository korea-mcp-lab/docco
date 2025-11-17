"""
고도화된 하이브리드 RAG Agent (LangGraph StateGraph 기반)
- Pinecone Hybrid Search (Dense + Sparse Vector)
  - Dense: 의미적 유사도 검색 (Upstage Embeddings)
  - Sparse: BM25 키워드 매칭
- 메타데이터 기반 리랭킹 (최신성 + 인기도)
- LLM 답변 생성
"""
import asyncio
from typing import Dict, Any, List, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, HumanMessage
from langchain.chat_models.base import init_chat_model
from langgraph.graph import StateGraph, START, END

from app.core.config import settings
from app.core.agents.rag_utils import hybrid_search, HybridSearchResult
from app.db.session import AsyncSessionFactory


# =====================================
# 📦 상태(State) 정의
# =====================================

class RAGAgentState(TypedDict):
    """RAG 워크플로우 상태"""
    messages: List[Any]  # 대화 메시지
    team_id: Optional[int]  # 팀 ID
    query: str  # 사용자 질문
    search_results: List[HybridSearchResult]  # 하이브리드 검색 결과
    context: str  # LLM에 전달할 컨텍스트
    answer: str  # 최종 답변
    references: List[str]  # 참조 문서 목록


# =====================================
# 📦 데이터 모델
# =====================================

class RAGResponse(BaseModel):
    """RAG 응답 결과"""
    answer: str
    references: List[str] = Field(default_factory=list)
    search_results_count: int = 0
    search_method: str = "hybrid"  # "hybrid", "pinecone", "bm25"


# =====================================
# 🔧 LLM 클라이언트 초기화
# =====================================

# 싱글톤 패턴으로 LLM 클라이언트 관리
_llm_client = None

def get_llm_client() -> ChatOpenAI:
    """
    RAG용 LLM 클라이언트 반환 (싱글톤)
    
    Returns:
        ChatOpenAI: 초기화된 LLM 클라이언트
    """
    global _llm_client
    if _llm_client is None:
        print("🔵 [INIT] RAG용 ChatOpenAI LLM 클라이언트 초기화...")
        _llm_client = init_chat_model(
            model="gpt-4o-mini", 
            model_provider="openai",
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
            temperature=0.2
        )
    return _llm_client


# =====================================
# 🔧 노드 함수들 (LangGraph StateGraph)
# =====================================

async def hybrid_search_node(state: RAGAgentState) -> RAGAgentState:
    """
    Step 1: Pinecone 하이브리드 검색 (Dense + Sparse + Metadata Ranking)
    
    Args:
        state: RAG 워크플로우 상태
    
    Returns:
        업데이트된 state (search_results 추가)
    """
    query = state["query"]
    team_id = state["team_id"]
    
    print(f"🔍 [1/3] 하이브리드 검색 시작...")
    print(f"  📝 Query: {query}")
    print(f"  🏢 Team ID: {team_id}")
    
    # 데이터베이스 세션 생성 (메타데이터 조회용)
    async with AsyncSessionFactory() as db:
        # Pinecone 하이브리드 검색 실행 (Dense + Sparse + Metadata Ranking)
        search_results = await hybrid_search(
            query=query,
            team_id=team_id,
            db=db,
            top_k=5,
            alpha=0.6  # Dense vector weight (Sparse는 0.4)
        )
    
    print(f"✅ [1/3] 완료: {len(search_results)}개 문서 검색")
    
    return {
        **state,
        "search_results": search_results
    }


def build_context_node(state: RAGAgentState) -> RAGAgentState:
    """
    Step 2: 검색 결과로부터 LLM 컨텍스트 구성
    
    Args:
        state: RAG 워크플로우 상태
    
    Returns:
        업데이트된 state (context, references 추가)
    """
    search_results = state.get("search_results", [])
    
    print(f"📝 [2/3] 컨텍스트 구성 중... (최대 3개 문서 사용)")
    
    if not search_results:
        return {
            **state,
            "context": "",
            "references": []
        }
    
    contexts = []
    references = []
    
    for idx, result in enumerate(search_results[:5], 1):
        context = (
            f"**문서 제목**: {result.title}\n"
            f"**문서 유형**: {result.doc_type}\n"
            f"**최종 점수**: {result.final_score:.3f}\n"
            f"**검색 소스**: {result.source}\n"
            f"**내용**: {result.content[:800]}\n"
            f"**출처**: {result.url}\n"
        )
        contexts.append(context)
        references.append(result.title)
        
        print(f"  ✓ [{idx}/5] {result.title[:40]} "
              f"(score: {result.final_score:.3f}, source: {result.source})")
    
    context_text = "\n\n---\n\n".join(contexts)
    
    print(f"✅ [2/3] 완료: {len(contexts)}개 문서 컨텍스트 생성")
    
    return {
        **state,
        "context": context_text,
        "references": references
    }


async def generate_answer_node(state: RAGAgentState) -> RAGAgentState:
    """
    Step 3: LLM을 사용하여 최종 답변 생성
    
    Args:
        state: RAG 워크플로우 상태
    
    Returns:
        업데이트된 state (answer 추가)
    """
    query = state["query"]
    context = state.get("context", "")
    references = state.get("references", [])
    search_results = state.get("search_results", [])
    
    print(f"🤖 [3/3] LLM 답변 생성 중...")
    
    # 컨텍스트가 없으면 에러 메시지 반환
    if not context:
        answer = "❌ 질문과 관련된 문서를 찾을 수 없습니다.\n노션에 관련 문서가 있다면 '동기화'를 먼저 실행해주세요."
        print(f"⚠️ [3/3] 컨텍스트 없음")
        return {
            **state,
            "answer": answer
        }
    
    # LLM 프롬프트 구성
    prompt = f"""
당신은 회사 회의록 및 기술 문서를 기반으로 질문에 답변하는 AI 어시스턴트입니다.
아래는 하이브리드 검색(벡터 검색 + 키워드 검색 + 메타데이터 랭킹)으로 찾은 관련 문서들입니다.

[관련 문서]
{context}

[사용자 질문]
{query}

[답변 요구사항]
1. 질문에 대한 명확하고 구체적인 답변 (2-3문단)
2. 답변의 근거가 되는 핵심 정보 명시
3. 추가로 참고하면 좋을 내용이 있다면 언급
4. 한국어로 전문적이면서도 이해하기 쉽게 작성

답변을 시작하세요:
"""
    
    llm_client = get_llm_client()
    result = await llm_client.ainvoke(prompt)
    answer = result.content
    
    # 참조 문서 및 메타 정보 추가
    if references:
        answer += f"\n\n---\n\n📚 **참조 문서** ({len(references)}개):\n"
        for i, ref in enumerate(references, 1):
            # 해당 문서의 검색 정보 추가
            doc_info = next((r for r in search_results if r.title == ref), None)
            if doc_info:
                answer += (f"{i}. {ref} "
                          f"(점수: {doc_info.final_score:.3f}, "
                          f"소스: {doc_info.source})\n")
            else:
                answer += f"{i}. {ref}\n"
    
    print(f"✅ [3/3] 완료: 답변 생성 완료 ({len(references)}개 문서 참조)")
    
    return {
        **state,
        "answer": answer
    }



# =====================================
# 🎯 StateGraph 구성
# =====================================

def create_rag_graph() -> StateGraph:
    """하이브리드 RAG StateGraph 생성"""
    
    # 그래프 빌더 초기화
    graph_builder = StateGraph(RAGAgentState)
    
    # 노드 추가
    graph_builder.add_node("hybrid_search", hybrid_search_node)
    graph_builder.add_node("build_context", build_context_node)
    graph_builder.add_node("generate_answer", generate_answer_node)
    
    # 엣지 연결 (실행 순서 정의)
    graph_builder.add_edge(START, "hybrid_search")
    graph_builder.add_edge("hybrid_search", "build_context")
    graph_builder.add_edge("build_context", "generate_answer")
    graph_builder.add_edge("generate_answer", END)
    
    # 그래프 컴파일
    return graph_builder.compile()


# 전역 그래프 인스턴스
rag_graph = create_rag_graph()


# =====================================
# 🎯 메인 RAG Agent 노드 (LangGraph 호환)
# =====================================

async def rag_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Supervisor용 RAG 노드 (LangGraph 호환)
    하이브리드 검색 → 컨텍스트 구성 → LLM 답변 생성
    
    Args:
        state: LangGraph state
            - messages: 대화 메시지 목록
            - team_id: 팀 ID (필수)
    
    Returns:
        업데이트된 state
            - answer: 생성된 답변
            - references: 참조 문서 목록
            - messages: 업데이트된 메시지 목록
    """
    query = state["messages"][-1].content
    team_id = state.get("team_id")
    
    # team_id 검증
    if not team_id:
        raise ValueError("❌ team_id가 state에 없습니다. supervisor에서 team_id를 전달해야 합니다.")
    
    print(f"\n{'='*60}")
    print(f"🔍 [RAG Agent] 하이브리드 검색 RAG 시작")
    print(f"{'='*60}")
    print(f"📝 질문: {query}")
    print(f"🏢 Team ID: {team_id}")
    print(f"🔧 검색 방식: Pinecone (벡터) + BM25 (키워드) + 메타데이터 랭킹\n")
    
    try:
        # StateGraph 실행
        result = await rag_graph.ainvoke({
            "messages": state["messages"],
            "team_id": team_id,
            "query": query,
            "search_results": [],
            "context": "",
            "answer": "",
            "references": []
        })
        
        answer = result.get("answer", "")
        references = result.get("references", [])
        
        # 검색 결과가 없는 경우 처리
        if not answer or answer.startswith("❌"):
            print(f"\n⚠️ [RAG Agent] 검색 결과 없음\n")
        else:
            print(f"\n{'='*60}")
            print(f"✅ [RAG Agent] 완료: {len(references)}개 문서 참조")
            print(f"{'='*60}\n")
        
        return {
            **state,
            "answer": answer,
            "messages": state["messages"] + [AIMessage(content=answer)],
            "query": query,
            "references": references,
        }
    
    except Exception as e:
        print(f"\n❌ [RAG Agent] 오류 발생: {str(e)}")
        import traceback
        traceback.print_exc()
        print()
        
        error_msg = f"⚠️ 답변 생성 중 오류가 발생했습니다: {str(e)}"
        return {
            **state,
            "answer": error_msg,
            "messages": state["messages"] + [AIMessage(content=error_msg)],
            "references": []
        }


# =====================================
# 🔧 Tool 래퍼 (LangGraph create_react_agent용)
# =====================================

from langchain_core.tools import tool as langchain_tool
from langchain_core.runnables import RunnableConfig

@langchain_tool
async def rag_agent_tool(question: str, config: RunnableConfig) -> str:
    """
    팀의 문서를 검색하여 질문에 답변합니다.
    하이브리드 검색(벡터 + 키워드)을 사용하여 관련 문서를 찾고, AI가 답변을 생성합니다.
    
    Args:
        question: 사용자의 질문
        config: LangGraph RunnableConfig (team_id 포함)
    
    Returns:
        str: 생성된 답변
    """
    # config에서 team_id 추출
    team_id = config.get("configurable", {}).get("team_id")
    
    if not team_id:
        return "❌ team_id가 설정되지 않았습니다. 관리자에게 문의하세요."
    
    # RAG StateGraph 실행
    try:
        result = await rag_graph.ainvoke({
            "messages": [HumanMessage(content=question)],
            "team_id": team_id,
            "query": question,
            "search_results": [],
            "context": "",
            "answer": "",
            "references": []
        })
        
        answer = result.get("answer", "")
        references = result.get("references", [])
        
        # 답변 + 참조 문서 포맷팅
        if references:
            answer += f"\n\n📚 참조 문서:\n"
            for ref in references[:5]:  # 최대 5개만 표시
                answer += f"- {ref}\n"
        
        return answer
        
    except Exception as e:
        print(f"❌ RAG Tool 오류: {e}")
        import traceback
        traceback.print_exc()
        return f"⚠️ 답변 생성 중 오류가 발생했습니다: {str(e)}"