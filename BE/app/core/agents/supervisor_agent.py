import asyncio
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langchain.chat_models.base import init_chat_model
from app.utils.embeddings_pinecone import search_similar
from app.core.config import get_setting

# 올바른 모델명으로 수정
settings = get_setting()

_llm = None

def get_llm_client():
    global _llm
    if _llm is None:
        print("🔵 [INIT] Supervisor용 ChatOpenAI LLM 클라이언트 초기화...")
        # _llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.4)
        _llm = init_chat_model(
            model=settings.OPENAI_MODEL, 
            model_provider="openai",
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE
        )
    return _llm

# ======================================
# 🧩 Pydantic Output Schema 정의
# ======================================
class SupervisorDecision(BaseModel):
    next_agent: str = Field(
        ..., 
        description="라우팅할 다음 에이전트 이름: rag, sync, chitchat 중 하나"
    )
    reason: str = Field(..., description="선택 이유 요약")
    confidence: float = Field(
        default=0.5, 
        description="분류 확신도 (0.0~1.0)"
    )

# ======================================
# 🧠 Supervisor Prompt
# ======================================
SUPERVISOR_PROMPT = """
당신은 사용자 요청을 분석하여 아래 세 가지 중 어디로 보낼지 결정하는 Supervisor Agent입니다.

선택지는 다음과 같습니다:
1. "rag"  → 기존 문서에서 답변 가능한 질문 (회의록, 기술 문서, 프로젝트 관련)
2. "sync" → 노션 등의 데이터 '동기화' 또는 '업데이트' 관련 요청
3. "chitchat" → 문서나 프로젝트와 무관한 일반 대화 (인사, 농담 등)

판단 기준:
- "회의록", "문서", "프로젝트", "기술", "회고", "어떤 내용", "무엇을", "언제" 등 정보 검색 질문 → rag
- "동기화", "업데이트", "최신화", "갱신", "새로고침", "싱크" 등의 단어 포함 → sync
- "안녕", "고마워", "잘 지내", "날씨", "추천" 등 일상적 대화 → chitchat

중요: RAG로 분류할 때는 confidence를 높게 설정하세요 (0.7 이상).
"""

# ======================================
# 🧭 Supervisor Node (유사도 기반 분류 추가)
# ======================================
async def supervisor_node(state):
    """
    LangGraph용 Supervisor 노드 (Pydantic 기반 + 유사도 체크)
    """
    user_msg = state["messages"][-1].content
    team_id = state.get("team_id")
    
    if not team_id:
        raise ValueError("❌ team_id가 state에 없습니다. 초기 state에 team_id를 포함해야 합니다.")
    
    # 1️⃣ 동기화 키워드 체크 (우선순위 최상)
    sync_keywords = ["동기화", "업데이트", "최신화", "갱신", "새로고침", "싱크", "sync"]
    if any(keyword in user_msg.lower() for keyword in sync_keywords):
        return {
            "next_agent": "sync",
            "routing_context": {
                "reason": "동기화 관련 키워드 감지",
                "confidence": 1.0
            },
            "sync_triggered": True,
        }
    
    # 2️⃣ 유사도 기반 RAG 판단
    try:
        search_results = await search_similar(user_msg, team_id=team_id, top_k=3)
        if search_results and len(search_results.get("matches", [])) > 0:
            max_score = max([m["score"] for m in search_results["matches"]])
            
            # 유사도가 0.7 이상이면 RAG로 직접 라우팅
            if max_score >= 0.1:
                return {
                    "next_agent": "rag",
                    "routing_context": {
                        "reason": f"관련 문서 발견 (유사도: {max_score:.2f})",
                        "confidence": max_score,
                        "matched_docs": [m["metadata"]["title"] for m in search_results["matches"][:3]]
                    },
                    "sync_triggered": False,
                }
    except Exception as e:
        print(f"⚠️ [Supervisor] 유사도 검색 실패: {e}")
    
    # 3️⃣ LLM 기반 분류 (유사도가 낮거나 검색 실패 시)
    try:
        llm_client = get_llm_client()
        structured_llm = llm_client.with_structured_output(SupervisorDecision)
        decision = await structured_llm.ainvoke(
            [
                SystemMessage(content=SUPERVISOR_PROMPT),
                HumanMessage(content=user_msg)
            ]
        )
        
        return {
            "next_agent": decision.next_agent,
            "routing_context": {
                "reason": decision.reason,
                "confidence": decision.confidence
            },
            "sync_triggered": decision.next_agent == "sync",
        }
    except Exception as e:
        print(f"❌ [Supervisor] LLM 분류 실패: {e}")
        # 기본값: chitchat으로 라우팅
        return {
            "next_agent": "chitchat",
            "routing_context": {
                "reason": "분류 실패, 기본값 적용",
                "confidence": 0.0
            },
            "sync_triggered": False,
        }