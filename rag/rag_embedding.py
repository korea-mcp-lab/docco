"""
RAG 기반 문서 자동 생성 및 벡터 DB 임베딩 저장 시스템
"""

import os
from pathlib import Path
from datetime import datetime
from typing import TypedDict

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_upstage import UpstageEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import PromptTemplate
from langchain_core.documents import Document
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone
from langgraph.graph import StateGraph, END


# ==================== 환경 설정 ====================
load_dotenv()

# langchain 모듈 속성 오류 우회
import langchain
if not hasattr(langchain, 'verbose'):
    langchain.verbose = False
if not hasattr(langchain, 'debug'):
    langchain.debug = False
if not hasattr(langchain, 'llm_cache'):
    langchain.llm_cache = None

MODEL_NAME = "gpt-5"
llm = ChatOpenAI(model=MODEL_NAME, temperature=0)

print("✅ 모델 초기화 완료!")


# ==================== Pinecone 벡터 DB 설정 ====================
# Pinecone 초기화
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

# 인덱스 이름 설정
OPENAI_INDEX_NAME = "openai-test"
UPSTAGE_INDEX_NAME = "upstage-test"

# 인덱스 존재 확인
index_names = pc.list_indexes().names()
if OPENAI_INDEX_NAME in index_names:
    print(f"✅ OpenAI 인덱스 '{OPENAI_INDEX_NAME}' 존재 확인")
else:
    print(f"⚠️ OpenAI 인덱스 '{OPENAI_INDEX_NAME}'가 없습니다. Pinecone 콘솔에서 생성해주세요.")

if UPSTAGE_INDEX_NAME in index_names:
    print(f"✅ Upstage 인덱스 '{UPSTAGE_INDEX_NAME}' 존재 확인")
else:
    print(f"⚠️ Upstage 인덱스 '{UPSTAGE_INDEX_NAME}'가 없습니다. Pinecone 콘솔에서 생성해주세요.")

# 임베딩 모델 초기화
openai_embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
upstage_embeddings = UpstageEmbeddings(model="solar-embedding-1-large")


# ==================== 노드 함수 정의 ====================

def load_document(state):
    """문서 로드 노드"""
    file_path = state["file_path"]
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    return {"text": text, "file_path": file_path}


def classify_document(state):
    """문서 타입 분류 노드"""
    text = state["text"][:2000]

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
    - 만약 두 가지 이상 혼합되어 있으면, 기술 관련 논의가 포함된 경우 기술 회의로 우선 분류

    [출력 형식]
    문서 유형: "회의록" 또는 "기술 회의" 또는 "회고록"

    ---
    [문서 내용]
    {text}
    """

    result = llm.invoke(prompt)
    answer = result.content.strip()
    print(f"📝 분류 결과: {answer}")
    print("============================")
    doc_type = None

    for c in ["회의록", "기술 회의", "회고록"]:
        if c in answer:
            doc_type = c
            break

    if not doc_type:
        doc_type = "미분류"
        print("⚠️ 분류 실패: 기본값 '미분류'로 처리합니다.")
    
    print(f"✅ 문서 분류 완료: {doc_type}")
    return {
        "doc_type": doc_type,
        "text": state["text"],
        "file_path": state["file_path"]
    }


def node_meeting(state):
    """회의록 생성 노드"""
    with open("./templates/meeting_template.txt", "r", encoding="utf-8") as f:
        template_str = f.read()

    prompt = PromptTemplate(input_variables=["context"], template=template_str)
    formatted_prompt = prompt.format(context=state["text"])

    result = llm.invoke(formatted_prompt)
    print(f"✅ 회의록 생성 완료")
    return {"md_content": result.content, **state}


def node_retrospective(state):
    """회고록 생성 노드"""
    with open("./templates/retrospective_template.txt", "r", encoding="utf-8") as f:
        template_str = f.read()

    prompt = PromptTemplate(input_variables=["context"], template=template_str)
    formatted_prompt = prompt.format(context=state["text"])

    result = llm.invoke(formatted_prompt)
    print(f"✅ 회고록 생성 완료")
    return {"md_content": result.content, **state}


def node_techshare(state):
    """기술 회의록 생성 노드"""
    with open("./templates/tech_review_template.txt", "r", encoding="utf-8") as f:
        template_str = f.read()

    prompt = PromptTemplate(input_variables=["context"], template=template_str)
    formatted_prompt = prompt.format(context=state["text"])

    result = llm.invoke(formatted_prompt)
    print(f"✅ 기술 회의록 생성 완료")
    return {"md_content": result.content, **state}


def save_markdown(state):
    """마크다운 파일 저장 노드"""
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    base_name = Path(state["file_path"]).stem
    filename = f"{base_name}_{state['doc_type']}_{datetime.now().strftime('%Y%m%d_%H%M')}.md"
    file_path = output_dir / filename

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(state["md_content"])

    print(f"✅ Markdown 문서 저장 완료: {file_path}")
    return {"file_path": str(file_path), "doc_type": state["doc_type"], "md_content": state["md_content"]}


def save_to_vectordb(state):
    """생성된 Markdown 문서를 두 개의 Pinecone 인덱스에 저장"""
    
    # 저장된 파일에서 내용 읽기
    saved_file_path = state["file_path"]
    with open(saved_file_path, "r", encoding="utf-8") as f:
        md_content = f.read()
    
    # 텍스트 분할
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=['\n\n', '\n', ' ', '']
    )
    
    # Document 객체 생성
    doc = Document(
        page_content=md_content,
        metadata={
            "file_path": saved_file_path,
            "doc_type": state["doc_type"],
            "created_at": datetime.now().isoformat()
        }
    )
    
    # 문서 분할
    chunks = text_splitter.split_documents([doc])
    print(f"📄 문서를 {len(chunks)}개의 청크로 분할했습니다.")
    
    # 1. OpenAI 임베딩으로 openai-test 인덱스에 저장
    print(f"\n🔵 OpenAI 임베딩 (text-embedding-3-large) 시작...")
    openai_vectorstore = PineconeVectorStore.from_documents(
        documents=chunks,
        embedding=openai_embeddings,
        index_name=OPENAI_INDEX_NAME
    )
    print(f"✅ OpenAI 인덱스 '{OPENAI_INDEX_NAME}'에 {len(chunks)}개 청크 저장 완료")
    
    # 2. Upstage 임베딩으로 upstage-test 인덱스에 저장
    print(f"\n🟣 Upstage 임베딩 (solar-embedding-1-large) 시작...")
    upstage_vectorstore = PineconeVectorStore.from_documents(
        documents=chunks,
        embedding=upstage_embeddings,
        index_name=UPSTAGE_INDEX_NAME
    )
    print(f"✅ Upstage 인덱스 '{UPSTAGE_INDEX_NAME}'에 {len(chunks)}개 청크 저장 완료")
    
    print(f"\n🎉 모든 벡터 DB 저장 완료!")
    return state


# ==================== LangGraph 워크플로우 정의 ====================

# 상태 정의
class DocState(TypedDict):
    text: str
    file_path: str
    doc_type: str
    md_content: str


# 그래프 구성
graph = StateGraph(DocState)
graph.add_node("LoadDoc", load_document)
graph.add_node("Classify", classify_document)
graph.add_node("MeetingNode", node_meeting)
graph.add_node("TechShareNode", node_techshare)
graph.add_node("RetrospectiveNode", node_retrospective)
graph.add_node("Save", save_markdown)
graph.add_node("VectorDB", save_to_vectordb)

graph.add_edge("LoadDoc", "Classify")

# 문서 타입별 분기
graph.add_conditional_edges(
    "Classify",
    lambda state: state["doc_type"],
    {
        "회의록": "MeetingNode",
        "기술 회의": "TechShareNode",
        "회고록": "RetrospectiveNode",
    }
)

graph.add_edge("MeetingNode", "Save")
graph.add_edge("TechShareNode", "Save")
graph.add_edge("RetrospectiveNode", "Save")
graph.add_edge("Save", "VectorDB")

graph.set_entry_point("LoadDoc")
graph.set_finish_point("VectorDB")

app = graph.compile()

print("✅ LangGraph 워크플로우 구성 완료!")


# ==================== 실행 ====================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("사용법: python rag_embedding.py <문서_파일_경로>")
        print("예시: python rag_embedding.py ./documents/meeting.md")
        sys.exit(1)
    
    file_path = sys.argv[1]
    
    if not os.path.exists(file_path):
        print(f"❌ 파일을 찾을 수 없습니다: {file_path}")
        sys.exit(1)
    
    print(f"\n{'='*80}")
    print(f"📄 문서 처리 시작: {file_path}")
    print('='*80)
    
    result = app.invoke({"file_path": file_path})
    
    print("\n" + "="*80)
    print("📊 최종 결과")
    print("="*80)
    print(f"  • 입력 파일: {file_path}")
    print(f"  • 문서 타입: {result['doc_type']}")
    print(f"  • 저장 경로: {result['file_path']}")
    print(f"  • 임베딩: OpenAI & Upstage 인덱스에 저장 완료")
    print("="*80)
