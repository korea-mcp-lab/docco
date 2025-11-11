from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage
from app.utils.embeddings_pinecone import search_similar
from langchain.chat_models.base import init_chat_model
from app.core.config import get_setting
import asyncio

# LLM 초기화
settings = get_setting()
_llm = None

def get_llm_client():
    global _llm
    if _llm is None:
        print("🔵 [INIT] RAG용 ChatOpenAI LLM 클라이언트 초기화...")
        # _llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.4)
        _llm = init_chat_model(
            model=settings.OPENAI_MODEL, 
            model_provider="openai",
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE
        )

    return _llm

async def rag_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Pinecone 검색 + LLM 요약 기반 RAG 노드
    
    Args:
        state: LangGraph state (team_id 포함)
    
    Returns:
        업데이트된 state (answer, references 포함)
    """
    query = state["messages"][-1].content
    team_id = state.get("team_id")
    
    if not team_id:
        raise ValueError("❌ team_id가 state에 없습니다. supervisor에서 team_id를 전달해야 합니다.")
    
    print(f"🔍 [RAG] 사용자 질문: {query}")
    print(f"🏢 [RAG] Team ID: {team_id}")
    
    try:
        # 1️⃣ Pinecone 유사 문서 검색
        search_results = await search_similar(query, team_id=team_id, top_k=5)
        
        if not search_results or len(search_results.get("matches", [])) == 0:
            answer = "❌ 질문과 관련된 문서를 찾을 수 없습니다.\n노션에 관련 문서가 있다면 '동기화'를 먼저 실행해주세요."
            return {
                **state,
                "answer": answer,
                "messages": state["messages"] + [AIMessage(content=answer)],
                "references": []
            }
        
        # 2️⃣ 컨텍스트 구성
        contexts: List[str] = []
        references: List[str] = []
        
        for match in search_results["matches"]:
            meta = match["metadata"]
            score = match["score"]
            
            # 유사도가 0.6 이상인 것만 사용
            # if score < 0.6:
            #     continue
            
            contexts.append(
                f"**문서 제목**: {meta.get('title')}\n"
                f"**문서 유형**: {meta.get('type')}\n"
                f"**유사도**: {score:.2f}\n"
                f"**내용**: {meta.get('text', '')}\n"
                f"**출처**: {meta.get('url', 'N/A')}\n"
            )
            references.append(meta.get('title'))
        
        if not contexts:
            answer = "⚠️ 유사도가 낮은 문서만 발견되었습니다. 더 구체적인 질문을 해주세요."
            return {
                **state,
                "answer": answer,
                "messages": state["messages"] + [AIMessage(content=answer)],
                "references": []
            }
        
        context_text = "\n\n---\n\n".join(contexts[:3])  # 상위 3개만 사용
        
        # 3️⃣ LLM에 질의 (검색된 문서를 기반으로 답변 생성)
        prompt = f"""
당신은 회사 회의록 및 기술 문서를 기반으로 질문에 답변하는 AI 어시스턴트입니다.
아래는 관련 문서들의 내용입니다. 이 내용을 참고하여 질문에 구체적이고 정확하게 답변하세요.

[관련 문서]
{context_text}

[사용자 질문]
{query}

[출력 형식]
1. 질문에 대한 명확한 답변 (2-3문단)
2. 답변의 근거가 되는 핵심 정보
3. 추가로 참고하면 좋을 문서나 내용 (선택사항)

답변은 한국어로 작성하고, 전문적이면서도 이해하기 쉽게 설명하세요.
"""
        
        llm_client = get_llm_client()
        
        result = await llm_client.ainvoke(prompt)
        answer = result.content
        
        # 참조 문서 목록 추가
        if references:
            answer += f"\n\n---\n\n📚 **참조 문서**:\n"
            for i, ref in enumerate(references[:5], 1):
                answer += f"{i}. {ref}\n"
        
        print(f"✅ [RAG] 답변 생성 완료 ({len(references)}개 문서 참조)")
        
        return {
            **state,
            "answer": answer,
            "messages": state["messages"] + [AIMessage(content=answer)],
            "query": query,
            "references": references,
        }
    
    except Exception as e:
        print(f"❌ [RAG] 오류 발생: {e}")
        error_msg = f"⚠️ 답변 생성 중 오류가 발생했습니다: {str(e)}"
        return {
            **state,
            "answer": error_msg,
            "messages": state["messages"] + [AIMessage(content=error_msg)],
            "references": []
        }