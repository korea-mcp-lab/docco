"""
RAG 기반 회의록/기술문서/회고록 자동 생성 및 벡터 DB 저장 및 챗봇 시스템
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


# ==================== RAG 챗봇 기능 ====================

def search_similar_documents(query: str, index_name: str = "openai-test", top_k: int = 3):
    """
    Vector DB에서 유사한 문서 검색
    
    Args:
        query: 사용자 질의
        index_name: 검색할 Pinecone 인덱스 이름 (기본값: "openai-test")
        top_k: 가져올 상위 문서 개수
    
    Returns:
        검색된 문서 리스트 (content, metadata 포함)
    """
    print(f"\n🔍 질의 검색 중: '{query}'")
    print(f"📊 인덱스: {index_name}, 상위 {top_k}개 문서 검색")
    
    # 인덱스에 따라 적절한 임베딩 모델 선택
    if index_name == OPENAI_INDEX_NAME:
        embeddings = openai_embeddings
    elif index_name == UPSTAGE_INDEX_NAME:
        embeddings = upstage_embeddings
    else:
        raise ValueError(f"지원하지 않는 인덱스: {index_name}")
    
    # VectorStore 연결
    vectorstore = PineconeVectorStore(
        index_name=index_name,
        embedding=embeddings
    )
    
    # 유사도 검색 (score와 함께 반환)
    results = vectorstore.similarity_search_with_score(query, k=top_k)
    
    print(f"✅ {len(results)}개 문서 검색 완료\n")
    
    return results


def extract_source_info(results):
    """
    검색 결과에서 출처 정보 추출
    
    Args:
        results: similarity_search_with_score 결과
    
    Returns:
        출처 정보 리스트 (파일명, 문서타입, 생성일자, 유사도 점수)
    """
    sources = []
    seen_files = set()  # 중복 제거용
    
    for doc, score in results:
        metadata = doc.metadata
        # 'file_path' 또는 'source' 키 모두 지원 (하위 호환성)
        file_path = metadata.get('file_path') or metadata.get('source', 'Unknown')
        
        # 중복 파일 체크
        if file_path in seen_files:
            continue
        seen_files.add(file_path)
        
        source_info = {
            'file_path': file_path,
            'file_name': Path(file_path).name,
            'doc_type': metadata.get('doc_type', 'Unknown'),
            'created_at': metadata.get('created_at', 'Unknown'),
            'similarity_score': round(1 - score, 4)  # 거리를 유사도로 변환
        }
        sources.append(source_info)
    
    return sources


def generate_answer_with_context(query: str, contexts: list):
    """
    검색된 컨텍스트를 기반으로 LLM 답변 생성
    
    Args:
        query: 사용자 질의
        contexts: 검색된 문서 컨텍스트 리스트
    
    Returns:
        생성된 답변
    """
    # 컨텍스트 결합
    context_text = "\n\n".join([
        f"[문서 {i+1}]\n{doc.page_content}"
        for i, (doc, _) in enumerate(contexts)
    ])
    
    # RAG 프롬프트 구성
    prompt_template = """당신은 문서 기반 질의응답 전문 AI 어시스턴트입니다.

아래 제공된 문서 내용을 바탕으로 사용자의 질문에 정확하고 상세하게 답변해주세요.

[참고 문서]
{context}

[사용자 질문]
{question}

[답변 작성 가이드]
1. 제공된 문서의 내용을 기반으로만 답변하세요.
2. 문서에 없는 내용은 추측하지 말고 "문서에서 해당 정보를 찾을 수 없습니다"라고 명시하세요.
3. 구체적이고 명확하게 답변하되, 간결하게 작성하세요.
4. 답변 내용에 출처나 문서 번호를 언급하지 마세요. 순수하게 답변만 작성하세요.

답변:"""

    prompt = PromptTemplate(
        template=prompt_template,
        input_variables=["context", "question"]
    )
    
    # LLM 호출
    chain = prompt | llm
    response = chain.invoke({
        "context": context_text,
        "question": query
    })
    
    return response.content


def chat(query: str, index_name: str = "openai-test", top_k: int = 3):
    """
    RAG 챗봇 메인 함수
    
    Args:
        query: 사용자 질의
        index_name: 검색할 인덱스 (기본값: "openai-test")
        top_k: 검색할 문서 개수
    
    Returns:
        dict: {
            'answer': 생성된 답변,
            'sources': 출처 파일 리스트
        }
    """
    print("\n" + "="*80)
    print("🤖 RAG 챗봇 시작")
    print("="*80)
    
    # Step 1: Vector DB 검색
    search_results = search_similar_documents(query, index_name, top_k)
    
    # Step 2: 출처 정보 추출
    sources = extract_source_info(search_results)
    
    # Step 3: LLM 답변 생성
    print("🧠 AI 답변 생성 중...")
    answer = generate_answer_with_context(query, search_results)
    print("✅ 답변 생성 완료\n")
    
    # 결과 반환
    result = {
        'answer': answer,
        'sources': sources
    }
    
    return result


def print_chat_result(result: dict):
    """챗봇 결과를 보기 좋게 출력"""
    print("\n" + "="*80)
    print("💬 답변")
    print("="*80)
    print(result['answer'])
    print("\n" + "-"*80)
    print("📚 참고 문서 출처")
    print("-"*80)
    
    for i, source in enumerate(result['sources'], 1):
        print(f"\n[{i}] {source['file_name']}")
        print(f"    • 파일 경로: {source['file_path']}")
        print(f"    • 문서 타입: {source['doc_type']}")
        print(f"    • 생성 일자: {source['created_at']}")
        print(f"    • 유사도: {source['similarity_score']}")
    
    print("\n" + "="*80)


# ==================== 실행 ====================

if __name__ == "__main__":
    # 테스트 실행 선택
    import sys
    
    # 문서 처리 모드 (기본값)
    if len(sys.argv) == 1:
        print("\n[모드 1] 문서 처리 및 벡터 DB 저장")
        result = app.invoke({"file_path": "./documents/doc.md"})
        print("\n" + "="*50)
        print("📊 최종 결과:")
        print(f"  - 문서 타입: {result['doc_type']}")
        print(f"  - 저장 경로: {result['file_path']}")
        print("="*50)
    
    # 챗봇 모드
    elif sys.argv[1] == "chat":
        print("\n[모드 2] RAG 챗봇 테스트")
        
        # 테스트 질의
        test_queries = [
            "회의에서 논의된 주요 내용은 무엇인가요?",
            "성능 개선과 관련되어 어떤 논의가 있었나요?",
            "기술적으로 개선이 필요한 부분은 무엇인가요?"
        ]
        
        for query in test_queries:
            print(f"\n\n{'='*80}")
            print(f"질의: {query}")
            print('='*80)
            
            result = chat(query, index_name="openai-test", top_k=3)
            print_chat_result(result)
            
            print("\n" + "─"*80 + "\n")
    
    else:
        print("사용법:")
        print("  python rag_md.py          # 문서 처리 모드")
        print("  python rag_md.py chat     # 챗봇 테스트 모드")
