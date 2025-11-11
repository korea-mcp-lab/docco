# utils/document_classifier.py
from langchain.chat_models.base import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from datetime import datetime
from pathlib import Path

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.prompts import PromptTemplate
from app.core.config import settings

# =====================================
# ⚙️ 환경 설정 및 경로 설정
# =====================================

# 현재 파일의 디렉토리 기준으로 프로젝트 루트 찾기
BASE_DIR = Path(__file__).resolve().parent.parent  # app/ 디렉토리
PROMPTS_DIR = BASE_DIR / "core" / "prompts"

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
    text = state["text"][:2000]  # 긴 문서는 앞부분만 사용 (LLM context 절약)

    prompt = f"""
    아래는 프로젝트트 문서의 일부입니다.
    문서의 목적, 서술 방식, 어조, 구조, 그리고 발화 시점(누가 말하는가)을 분석하여
    아래 네 가지 중 어떤 유형에 가장 부합하는지 판단하세요.

    [가능한 문서 유형]
    1. 회의록
        - 팀 또는 프로젝트 회의 내용을 정리한 문서
        - 핵심 특징:
            • 회의 일시, 참석자, 안건, 결정사항, Action Item 등이 포함됨
            • 여러 명의 발화나 관점이 섞여 있음 (예: “A가 제안함”, “B가 우려함”)
            • 문체가 일관되지 않으며, ‘논의’, ‘합의’, ‘결정’ 등의 표현이 반복됨
        - 목적: 회의 결과 및 논의 과정을 기록하여 후속 조치를 명확히 하기 위함

    2. 회고록
        - 프로젝트나 스프린트 종료 후 느낀 점, 배운 점, 개선점을 공유하는 문서
        - 핵심 특징:
            • 개인 혹은 팀의 경험을 되돌아보며 성찰적 어조 사용
            • “느꼈다”, “배웠다”, “잘된 점”, “아쉬운 점”, “개선점” 등의 표현 등장
            • 감정적 어휘나 서술적 문장이 많음
        - 목적: 향후 개선을 위한 피드백과 학습 공유

    3. 기술문서
        - 기술적 구현, 시스템 구조, 설계 의도, 문제 해결 과정을 기록한 문서
        - 핵심 특징:
            • 대부분 한 명의 작성자가 일관된 시점에서 작성함 (1인 관점 유지)
            • 문제 정의 → 기술적 접근 → 결과 / 개선 요약의 논리적 구조
            • 코드, 아키텍처, 데이터 흐름, 성능 지표 등 구체적 기술 요소 포함
            • “왜 이렇게 설계했는가”, “이 접근을 선택한 이유”, “성능이 개선되었다” 등 근거 중심
        - 목적: 기술적 의사결정과 구현 경험을 지식으로 공유하기 위함

    4. 가이드
        - 특정 작업을 수행하는 절차나 설정 방법을 안내하는 문서
        - 핵심 특징:
            • 단계별 절차, 명령어, 설정 예시 등 실무 중심 설명
            • “설치 방법”, “실행 절차”, “환경 설정”, “배포 가이드” 등의 표현 등장
            • 명령형 어조(예: ‘입력한다’, ‘클릭한다’, ‘실행한다’) 자주 사용
        - 목적: 다른 사람이 동일한 절차를 따라할 수 있도록 안내하기 위함

    [판단 규칙]
    - 문서의 **주요 목적(intent)**, **어조**, **서술 시점(화자 수)**, **논리 구조**를 기준으로 판단합니다.
    - 문서가 복합적인 경우, 우선순위는 다음과 같습니다:
        기술문서 > 가이드 > 회의록 > 회고록
        (즉, 기술적 설명이 포함되면 기술문서로 우선 분류)
    - '여러 명의 시점 또는 발화자가 등장'하면 회의록 가능성이 높습니다.
    - '하나의 일관된 서술자(작성자)가 기술적 근거를 중심으로 설명'하면 기술문서로 판단합니다.

    [출력 형식]
    아래 중 하나만 정확히 출력하세요:
    - 회의록
    - 회고록
    - 기술문서
    - 가이드

    ---
    [문서 내용]
    {text}
    """

    result = get_classify_llm.invoke([
        SystemMessage(content="당신은 프로젝트 내부 문서의 구조와 목적을 분석하여 유형을 분류하는 전문 문서 분류기입니다."),
        HumanMessage(content=prompt)
    ])

    answer = result.content.strip()
    doc_type = None

    for c in ["회의록", "회고록", "기술문서", "가이드"]:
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
        "회의록": PROMPTS_DIR / "meeting_prompt.txt",
        "회고록": PROMPTS_DIR / "retrospective_prompt.txt",
        "기술문서": PROMPTS_DIR / "engineering_note_prompt.txt",
        "가이드": PROMPTS_DIR / "tech_guide_prompt.txt"
    }
    
    template_path = template_map.get(doc_type)
    
    # 템플릿이 없으면 원본 반환
    if not template_path or not template_path.exists():
        print(f"⚠️  템플릿 없음 ({template_path}), 원본 사용")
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
