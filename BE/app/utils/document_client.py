# utils/document_classifier.py
from langchain.chat_models.base import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from datetime import datetime
from pathlib import Path

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.prompts import PromptTemplate
from app.core.config import get_setting

# =====================================
# ⚙️ 환경 설정
# =====================================

settings = get_setting()
_document_classify_llm = None
_technical_writing_llm = None

def get_classify_llm():
    """분류용 LLM 클라이언트 (지연 초기화)"""
    global _document_classify_llm
    if _document_classify_llm is None:
        print("🔵 [INIT] 'document_classify_llm' (gpt-4o-mini) 클라이언트 초기화...")
        _document_classify_llm = init_chat_model(
            "gpt-4o-mini", 
            model_provider="openai",
            api_key=settings.OPENAI_API_KEY,   
            base_url=settings.OPENAI_API_BASE
        )
    return _document_classify_llm

def get_technical_llm():
    """기술문서 작성용 LLM 클라이언트 (지연 초기화)"""
    global _technical_writing_llm
    if _technical_writing_llm is None:
        print("🔵 [INIT] 'technical_writing_llm' (gpt-5) 클라이언트 초기화...")
        _technical_writing_llm = init_chat_model(
            "gpt-5",
            model_provider="openai",
            api_key=settings.OPENAI_API_KEY,   
            base_url=settings.OPENAI_API_BASE
        )
        
    return _technical_writing_llm

# =====================================
# 🧠 classify_document 함수
# =====================================
def classify_document(state: dict):
    """
    문서 내용을 기반으로 문서 유형을 분류합니다.
    입력: {"text": str, "file_path": str}
    출력: {"doc_type": str, "text": str, "file_path": str}
    """
    text = state["text"][:2000]  # 너무 긴 문서는 앞부분만 사용 (LLM context 절약)

    prompt = f"""
    아래 문서의 성격을 분류하세요.

    [가능한 카테고리: "회의록", "기술 회의", "회고록"]

    1. 회의록
        - 일정, 기획, 진행상황, 업무 조율 등 '회의 중 논의된 내용' 중심의 문서
        - 예시: "다음 스프린트 일정은 10월 5일로 확정했다.", "요구사항 명세 변경에 대한 논의"

    2. 기술 회의
        - 시스템 구조, 아키텍처 설계, 성능 개선, 기술 스택, API 설계 등
        - 예시: "Redis 캐시 구조 변경", "DB 인덱스 튜닝", "Spring Boot 구조 개선 논의"
        - '성능 개선', '기술 검토', '아키텍처', '리팩토링' 등의 단어가 포함된 경우 기술 회의로 분류

    3. 회고록
        - 지난 기간 동안의 활동을 되돌아보며 배운 점, 잘한 점, 아쉬운 점 등을 서술하는 문서
        - 예시: "이번 스프린트에서 협업의 중요성을 느꼈다.", "성과와 개선점을 공유하며 회고를 진행했다."
        - '지난 프로젝트', '이번 스프린트 회고', '느낀 점', '배운 점' 등의 단어가 포함된 경우 회고록으로 분류

    [분류 규칙]
    - 문서에 '성능 개선', 'API 설계', '기술 검토', 'DB', '서버', '아키텍처' 등의 단어가 포함되어 있다면 → 기술 회의로 분류
    - 문서에 '일정', '회의', '기획', '참석자', '논의' 등의 단어가 주로 등장하면 → 회의록으로 분류
    - 문서에 '회고', '지난', '성과', '느낀 점', '배운 점'이 등장하고, 과거 시제의 문장이 많다면 → 회고록으로 분류
    - 두 가지 이상 혼합되어 있으면, 기술 관련 논의가 포함된 경우 기술 회의로 우선 분류

    [출력 형식]
    문서 유형만 아래 중 하나로 출력하세요:
    - 회의록
    - 기술 회의
    - 회고록

    ---
    [문서 내용]
    {text}
    """

    llm_client = get_classify_llm()
    result = llm_client.invoke([
        SystemMessage(content="문서의 내용을 분석하여 문서의 유형을 결정하는 문서 분류기입니다."),
        HumanMessage(content=prompt)
    ])

    answer = result.content.strip()
    doc_type = None

    for c in ["회의록", "기술 회의", "회고록"]:
        if c in answer:
            doc_type = c
            break

    if not doc_type:
        doc_type = "미분류"
        print("⚠️ 분류 실패: 기본값 '미분류'로 처리합니다.")

    print(f"📝 분류 결과: {doc_type}")
    return {
        "doc_type": doc_type,
        "text": state["text"],
        "file_path": state["file_path"]
    }

def apply_technical_writing(content: str, doc_type: str, title: str) -> str:
    """문서 타입에 맞는 Technical Writing 적용"""
    template_map = {
        "회의록": "./prompts/meeting_prompt.txt",
        "기술 회의": "./prompts/tech_review_prompt.txt",
        "회고록": "./prompts/retrospective_prompt.txt"
    }
    
    template_path = template_map.get(doc_type)
    
    # 템플릿이 없으면 원본 반환
    if not template_path or not Path(template_path).exists():
        print(f"⚠️  템플릿 없음, 원본 사용")
        return content
    
    # 템플릿 로드
    with open(template_path, "r", encoding="utf-8") as f:
        template_str = f.read()
    
    prompt = PromptTemplate(input_variables=["context"], template=template_str)
    formatted_prompt = prompt.format(context=content)
    
    llm_client = get_technical_llm()
    result = llm_client.invoke(formatted_prompt)
    return result.content

def save_as_markdown(title: str, doc_type: str, content: str) -> str:
    """MD 파일로 저장"""
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)
    
    safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()
    filename = f"{safe_title}_{doc_type}_{datetime.now().strftime('%Y%m%d_%H%M')}.md"
    file_path = output_dir / filename
    
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)
    
    return str(file_path)
