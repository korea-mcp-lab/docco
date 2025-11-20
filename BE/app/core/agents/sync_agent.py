"""
Notion → 문서 분류 → 임베딩 저장(Pinecone)
LangGraph StateGraph로 구성된 Sync Agent
"""
import os
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field
from typing_extensions import TypedDict
from langchain_core.tools import tool
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from sqlalchemy import text

from langchain_core.runnables import RunnableConfig 
from app.models.tokens import TokenSource

from app.core.config import settings
from app.db.session import AsyncSessionFactory
from app.core.agents.sync_utils.notion_client import NotionClient
from app.core.agents.sync_utils.document_client import classify_document, apply_technical_writing
from app.core.agents.sync_utils.embeddings_pinecone import embed_and_store, setup_pinecone_index
from app.core.agents.sync_utils.crud_sync import save_notion_document


# =====================================
# 🔒 세마포어 관리 클래스
# =====================================

class SemaphoreManager:
    """각 노드별 세마포어를 중앙에서 관리하는 클래스"""
    
    # 기본 동시성 제한 값
    DEFAULT_LIMITS = {
        "fetch_page_content": 50,      # Notion API (상대적으로 빠름)
        "classify_documents": 100,       # LLM API (분류)
        "apply_technical_writing": 100,  # LLM API (개선)
        "save_to_mysql": 100,            # DB 저장
        "embed_to_pinecone": 50,       # 임베딩 API
    }
    
    _instance = None
    _semaphores: Dict[str, asyncio.Semaphore] = {}
    
    def __new__(cls):
        """싱글톤 패턴"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """세마포어 초기화"""
        for node_name, limit in self.DEFAULT_LIMITS.items():
            self._semaphores[node_name] = asyncio.Semaphore(limit)
    
    def get_semaphore(self, node_name: str) -> asyncio.Semaphore:
        """
        노드 이름에 해당하는 세마포어 반환
        
        Args:
            node_name: 노드 이름 (예: "fetch_page_content", "classify_documents" 등)
        
        Returns:
            asyncio.Semaphore: 해당 노드의 세마포어 인스턴스
        """
        if node_name not in self._semaphores:
            # 기본값으로 생성
            default_limit = self.DEFAULT_LIMITS.get(node_name, 10)
            self._semaphores[node_name] = asyncio.Semaphore(default_limit)
        
        return self._semaphores[node_name]
    
    def update_limit(self, node_name: str, new_limit: int):
        """
        특정 노드의 동시성 제한 값 변경
        
        Args:
            node_name: 노드 이름
            new_limit: 새로운 동시성 제한 값
        """
        if node_name in self._semaphores:
            # 기존 세마포어는 그대로 두고, 새로 생성
            # (실행 중인 작업에는 영향 없음)
            self._semaphores[node_name] = asyncio.Semaphore(new_limit)
            self.DEFAULT_LIMITS[node_name] = new_limit
        else:
            # 새 노드 추가
            self._semaphores[node_name] = asyncio.Semaphore(new_limit)
            self.DEFAULT_LIMITS[node_name] = new_limit
    
    def get_current_limit(self, node_name: str) -> int:
        """
        현재 노드의 동시성 제한 값 조회
        
        Args:
            node_name: 노드 이름
        
        Returns:
            int: 현재 동시성 제한 값
        """
        return self.DEFAULT_LIMITS.get(node_name, 10)
    
    def get_all_limits(self) -> Dict[str, int]:
        """
        모든 노드의 동시성 제한 값 조회
        
        Returns:
            Dict[str, int]: 노드 이름과 제한 값의 딕셔너리
        """
        return self.DEFAULT_LIMITS.copy()


# 전역 세마포어 매니저 인스턴스
semaphore_manager = SemaphoreManager()


# =====================================
# 📦 상태(State) 정의
# =====================================

class SyncAgentState(TypedDict):
    """Notion 동기화 워크플로우 상태"""
    team_id: Optional[int]
    api_tokens: Dict[TokenSource, str]  # API 토큰 딕셔너리
    notion_api_key: Optional[str] # 추출된 Notion API 키
    start_time: Optional[str]  # 동기화 시작 시간 (ISO format)
    pages: List[Dict[str, Any]]  # Notion 페이지 목록
    synced_documents: List[Dict[str, Any]]  # 동기화된 문서 목록
    failed_documents: List[str]  # 실패한 문서 제목 목록
    message: str  # 최종 메시지


# =====================================
# 📦 데이터 모델
# =====================================

class NotionPage(BaseModel):
    """Notion 페이지 데이터"""
    page_id: str
    title: str
    url: str
    last_edited_time: str
    content: str = ""


class DocumentInfo(BaseModel):
    """동기화된 문서 정보"""
    title: str
    doc_type: str
    chunks: int
    document_id: Optional[int] = None


class SyncResult(BaseModel):
    """동기화 결과"""
    success_count: int = 0
    failed_count: int = 0
    synced_documents: List[DocumentInfo] = Field(default_factory=list)
    failed_documents: List[str] = Field(default_factory=list)
    message: str = ""


# =====================================
# 🔧 노드 함수들
# =====================================

async def setup_environment_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 1: 환경 설정 및 리소스 초기화
    """
    print("🔧 [1/8] 환경 설정 및 초기화 시작...")
    
    # 1. 실행 시간 기록
    start_time = datetime.now()
    print(f"  🕐 동기화 시작 시간: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 2. team_id 유효성 검증
    team_id = state.get("team_id")
    if not team_id:
        print(f"  ❌ team_id가 없습니다. 동기화를 중단합니다.")
        return {
            **state,
            "start_time": start_time.isoformat(),
            "message": "❌ team_id가 필요합니다.",
            "failed_documents": ["team_id 없음"]
        }
    print(f"  ✅ team_id 확인: {team_id}")
    
    # 3. DB 연결 확인
    print(f"  🔍 데이터베이스 연결 확인 중...")
    try:
        async with AsyncSessionFactory() as db:
            # 간단한 쿼리로 연결 테스트
            result = await db.execute(text("SELECT 1"))
            await db.commit()  # 명시적 커밋
        print(f"  ✅ 데이터베이스 연결 정상")
    except Exception as e:
        print(f"  ❌ 데이터베이스 연결 실패: {e}")
        return {
            **state,
            "start_time": start_time.isoformat(),
            "message": f"❌ 데이터베이스 연결 실패: {str(e)}",
            "failed_documents": ["DB 연결 실패"]
        }
    
    # 4. Pinecone 인덱스 미리 설정 (백그라운드 준비)
    print(f"  ⚙️  Pinecone 인덱스 설정 시작... (team_id: {team_id})")
    try:
        await setup_pinecone_index(str(team_id))
        print(f"  ✅ Pinecone 인덱스 준비 완료")
    except Exception as e:
        print(f"  ⚠️  Pinecone 인덱스 설정 경고: {e}")
        # Pinecone 실패는 경고만 하고 계속 진행 (임베딩 단계에서 재시도)
    
    # 5. Notion API 키 확인
    print(f"  🔍 Notion API 연결 확인 중...")

    api_tokens = state.get("api_tokens", {})
    notion_api_key = api_tokens.get(TokenSource.NOTION)

    if not notion_api_key:
        print(f" 	❌ Notion API 키가 없습니다. (team_id: {team_id})")
        return {
            **state,
            "start_time": start_time.isoformat(),
            "message": f"❌ Notion API 키가 없습니다.",
            "failed_documents": ["Notion API 키 없음"]
        }
    
    try:
        notion = NotionClient(api_key=notion_api_key)  # 초기화만으로 API 키 검증
        print(f"  ✅ Notion API 연결 정상")
    except Exception as e:
        print(f"  ❌ Notion API 연결 실패: {e}")
        return {
            **state,
            "start_time": start_time.isoformat(),
            "message": f"❌ Notion API 연결 실패: {str(e)}",
            "failed_documents": ["Notion 연결 실패"]
        }
    
    # 6. 초기 상태 설정
    print(f"✅ [1/8] 환경 설정 완료!")
    
    return {
        **state,
        "start_time": start_time.isoformat(),
        "notion_api_key": notion_api_key,
        "pages": [],
        "synced_documents": [],
        "failed_documents": [],
        "message": ""
    }


async def fetch_notion_pages_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 2: Notion 페이지 목록 가져오기
    """
    print("📄 [2/8] Notion 페이지 목록 가져오기 시작...")
    
    notion_api_key = state.get("notion_api_key")
    notion = NotionClient(api_key=notion_api_key)
    all_pages = await notion.fetch_all_pages()
    
    pages = []
    for p in all_pages:
        page = {
            "page_id": p["id"],
            "title": p.get("title", "(제목 없음)"),
            "url": p.get("url", ""),
            "last_edited_time": p.get("last_edited_time", ""),
            "content": ""
        }
        pages.append(page)
    
    print(f"✅ [2/8] 완료: {len(pages)}개 페이지 발견")
    
    return {
        **state,
        "pages": pages,
        "synced_documents": [],
        "failed_documents": []
    }


async def fetch_page_content_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 3: 각 페이지의 본문 가져오기 (병렬 처리)
    """
    print(f"📝 [3/8] 페이지 본문 가져오기 시작... (총 {len(state['pages'])}개)")
    
    notion_api_key = state.get("notion_api_key")
    notion_client = NotionClient(api_key=notion_api_key)

    pages_with_content = []
    
    # 세마포어 매니저에서 세마포어 가져오기
    semaphore = semaphore_manager.get_semaphore("fetch_page_content")
    
    async def fetch_single_page(page: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
        """단일 페이지 본문 가져오기 (semaphore로 제한)"""
        async with semaphore:
            try:
                content = await notion_client.fetch_page_content(page["page_id"])
                if content.strip():
                    page["content"] = content
                    print(f"  ✓ [{idx}/{len(state['pages'])}] {page['title'][:50]}")
                    return page
                else:
                    print(f"  ⚠ [{idx}/{len(state['pages'])}] {page['title'][:50]} - 내용 없음")
                    return None
            except Exception as e:
                print(f"  ✗ [{idx}/{len(state['pages'])}] {page['title'][:50]} - {str(e)}")
                state["failed_documents"].append(page["title"])
                return None
    
    # 모든 페이지를 병렬로 처리
    tasks = [
        fetch_single_page(page, idx + 1)
        for idx, page in enumerate(state["pages"])
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 성공한 결과만 수집
    for result in results:
        if isinstance(result, dict) and result:
            pages_with_content.append(result)
        elif isinstance(result, Exception):
            print(f"  ✗ 예외 발생: {result}")
    
    print(f"✅ [3/8] 완료: {len(pages_with_content)}개 페이지 본문 가져옴")
    
    return {
        **state,
        "pages": pages_with_content
    }


async def classify_documents_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 4: 문서 분류 (병렬 처리)
    """
    print(f"🏷️  [4/8] 문서 분류 시작... (총 {len(state['pages'])}개)")
    
    classified_pages = []
    
    # 세마포어 매니저에서 세마포어 가져오기
    semaphore = semaphore_manager.get_semaphore("classify_documents")
    
    async def classify_single_document(page: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
        """단일 문서 분류 (semaphore로 제한)"""
        async with semaphore:
            try:
                # 문서 분류
                classify_result = await asyncio.to_thread(
                    classify_document, {"text": page["content"], "file_path": page["title"]}
                )
                page["doc_type"] = classify_result.get("doc_type", "미분류")
                print(f"  ✓ [{idx}/{len(state['pages'])}] {page['title'][:40]} → {page['doc_type']}")
                return page
            except Exception as e:
                print(f"  ✗ [{idx}/{len(state['pages'])}] {page['title'][:40]} - {str(e)}")
                state["failed_documents"].append(page["title"])
                return None
    
    # 모든 문서를 병렬로 분류
    tasks = [
        classify_single_document(page, idx + 1)
        for idx, page in enumerate(state["pages"])
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 성공한 결과만 수집
    for result in results:
        if isinstance(result, dict) and result:
            classified_pages.append(result)
        elif isinstance(result, Exception):
            print(f"  ✗ 예외 발생: {result}")
    
    print(f"✅ [4/8] 완료: {len(classified_pages)}개 문서 분류 완료")
    
    return {
        **state,
        "pages": classified_pages
    }


async def apply_technical_writing_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 5: Technical Writing 적용 (병렬 처리)
    """
    print(f"✍️  [5/8] Technical Writing 적용 시작... (총 {len(state['pages'])}개)")
    
    enhanced_pages = []
    
    # 세마포어 매니저에서 세마포어 가져오기
    semaphore = semaphore_manager.get_semaphore("apply_technical_writing")
    
    async def apply_tw_single_document(page: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
        """단일 문서에 Technical Writing 적용 (semaphore로 제한)"""
        async with semaphore:
            try:
                # Technical Writing 적용
                enhanced_content = await asyncio.to_thread(
                    apply_technical_writing, page["content"], page["doc_type"], page["title"]
                )
                page["enhanced_content"] = enhanced_content
                print(f"  ✓ [{idx}/{len(state['pages'])}] {page['title'][:40]}")
                return page
            except Exception as e:
                print(f"  ✗ [{idx}/{len(state['pages'])}] {page['title'][:40]} - {str(e)}")
                state["failed_documents"].append(page["title"])
                return None
    
    # 모든 문서를 병렬로 처리
    tasks = [
        apply_tw_single_document(page, idx + 1)
        for idx, page in enumerate(state["pages"])
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 성공한 결과만 수집
    for result in results:
        if isinstance(result, dict) and result:
            enhanced_pages.append(result)
        elif isinstance(result, Exception):
            print(f"  ✗ 예외 발생: {result}")
    
    print(f"✅ [5/8] 완료: {len(enhanced_pages)}개 문서 개선 완료")
    
    return {
        **state,
        "pages": enhanced_pages
    }


async def save_to_mysql_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 6: MySQL에 저장 (병렬 처리)
    """
    print(f"💾 [6/8] MySQL 저장 시작... (총 {len(state['pages'])}개)")
    
    # 세마포어 매니저에서 세마포어 가져오기
    semaphore = semaphore_manager.get_semaphore("save_to_mysql")
    
    async def save_single_document(page: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
        """단일 문서 저장 (semaphore로 제한)"""
        async with semaphore:
            try:
                async with AsyncSessionFactory() as db:
                    # MySQL 저장
                    saved_doc = await save_notion_document(
                        db=db,
                        page_id=page["page_id"],
                        title=page["title"],
                        content=page.get("enhanced_content", page["content"]),
                        doc_type=page["doc_type"],
                        url=page["url"],
                        last_edited_time=page["last_edited_time"],
                        team_id=state.get("team_id")
                    )
                    
                    if saved_doc:
                        page["document_id"] = saved_doc.id
                        print(f"  ✓ [{idx}/{len(state['pages'])}] {page['title'][:40]} → ID:{saved_doc.id}")
                        return page
                    else:
                        print(f"  ✗ [{idx}/{len(state['pages'])}] {page['title'][:40]} - 저장 실패")
                        state["failed_documents"].append(page["title"])
                        return None
            except Exception as e:
                print(f"  ✗ [{idx}/{len(state['pages'])}] {page['title'][:40]} - {str(e)}")
                state["failed_documents"].append(page["title"])
                return None
    
    # 모든 문서를 병렬로 저장
    tasks = [
        save_single_document(page, idx + 1)
        for idx, page in enumerate(state["pages"])
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 성공한 결과만 수집
    saved_pages = []
    for result in results:
        if isinstance(result, dict) and result:
            saved_pages.append(result)
        elif isinstance(result, Exception):
            print(f"  ✗ 예외 발생: {result}")
    
    # state 업데이트
    state["pages"] = saved_pages
    
    saved_count = len([p for p in saved_pages if "document_id" in p])
    print(f"✅ [6/8] 완료: {saved_count}개 문서 MySQL 저장 완료")
    
    return state


async def embed_to_pinecone_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 7: Pinecone에 임베딩 저장 (병렬 처리)
    """
    pages_to_embed = [p for p in state["pages"] if "document_id" in p]
    print(f"🔍 [7/8] Pinecone 임베딩 시작... (총 {len(pages_to_embed)}개)")
    
    # team_id 가져오기
    team_id = state.get("team_id")
    if not team_id:
        print(f"❌ [7/8] team_id가 없습니다. 임베딩을 건너뜁니다.")
        # 모든 페이지를 실패 처리
        for page in pages_to_embed:
            state["failed_documents"].append(page["title"])
        return state
    
    # Pinecone 인덱스 확인 (1번 노드에서 이미 설정됨, 캐시에서 즉시 반환)
    await setup_pinecone_index(str(team_id))
    
    # 세마포어 매니저에서 세마포어 가져오기
    semaphore = semaphore_manager.get_semaphore("embed_to_pinecone")
    
    async def embed_single_document(page: Dict[str, Any], idx: int) -> Optional[Dict[str, Any]]:
        """단일 문서 임베딩 (semaphore로 제한)"""
        async with semaphore:
            try:
                embed_data = {
                    "page_id": page["page_id"],
                    "title": page["title"],
                    "category": page["doc_type"],
                    "content": page.get("enhanced_content", page["content"]),
                    "source_type": "notion",
                    "source_updated_at": page["last_edited_time"],
                    "source_url": page["url"]
                }
                
                # team_id 전달
                embed_result = await embed_and_store(embed_data, team_id=str(team_id))
                
                if embed_result:
                    page["chunks"] = embed_result.get("chunks", 0)
                    print(f"  ✓ [{idx}/{len(pages_to_embed)}] {page['title'][:40]} → {page['chunks']} 청크")
                    return page
                else:
                    print(f"  ✗ [{idx}/{len(pages_to_embed)}] {page['title'][:40]} - 임베딩 실패")
                    state["failed_documents"].append(page["title"])
                    return None
                    
            except Exception as e:
                print(f"  ✗ [{idx}/{len(pages_to_embed)}] {page['title'][:40]} - {str(e)}")
                state["failed_documents"].append(page["title"])
                return None
    
    # 모든 문서를 병렬로 임베딩
    tasks = [
        embed_single_document(page, idx + 1)
        for idx, page in enumerate(pages_to_embed)
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 성공한 결과만 수집 및 동기화 성공 문서 목록에 추가
    embedded_pages = []
    for result in results:
        if isinstance(result, dict) and result:
            embedded_pages.append(result)
            # 동기화 성공 문서 목록에 추가
            state["synced_documents"].append({
                "title": result["title"],
                "doc_type": result["doc_type"],
                "chunks": result.get("chunks", 0),
                "document_id": result["document_id"]
            })
        elif isinstance(result, Exception):
            print(f"  ✗ 예외 발생: {result}")
    
    print(f"✅ [7/8] 완료: {len(state['synced_documents'])}개 문서 임베딩 완료")
    
    return state


async def generate_result_message_node(state: SyncAgentState) -> SyncAgentState:
    """
    Step 8: 최종 결과 메시지 생성
    """
    print(f"📝 [8/8] 결과 메시지 생성 중...")
    
    synced_docs = state["synced_documents"]
    failed_docs = state["failed_documents"]
    
    # 실행 시간 계산
    start_time_str = state.get("start_time")
    total_duration = None
    if start_time_str:
        try:
            start_time = datetime.fromisoformat(start_time_str)
            end_time = datetime.now()
            duration = end_time - start_time
            total_duration = duration
            # 시간 포맷팅 (초 단위, 필요시 분/시간 표시)
            total_seconds = int(duration.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            
            if hours > 0:
                duration_str = f"{hours}시간 {minutes}분 {seconds}초"
            elif minutes > 0:
                duration_str = f"{minutes}분 {seconds}초"
            else:
                duration_str = f"{seconds}초"
        except Exception as e:
            print(f"  ⚠️ 실행 시간 계산 실패: {e}")
            duration_str = "알 수 없음"
    else:
        duration_str = "알 수 없음"
    
    # 결과 메시지 생성
    result_msg = f"✅ Notion 동기화 완료!\n\n"
    result_msg += f"📊 성공: {len(synced_docs)}개 | 실패: {len(failed_docs)}개\n\n"
    
    if synced_docs:
        result_msg += "**처리된 문서:**\n"
        for doc in synced_docs[:3]:
            result_msg += f"- {doc['title']} ({doc['doc_type']}) - {doc['chunks']}개 청크\n"
        
        if len(synced_docs) > 3:
            result_msg += f"\n... 외 {len(synced_docs) - 3}개"
    
    if failed_docs:
        unique_failed = list(set(failed_docs))
        result_msg += f"\n\n⚠️ 실패한 문서: {', '.join(unique_failed[:5])}"
        if len(unique_failed) > 5:
            result_msg += f" 외 {len(unique_failed) - 5}개"
    
    print(f"✅ [8/8] 완료!")
    print(f"\n{'='*60}")
    print(f"🎉 전체 동기화 완료: 성공 {len(synced_docs)}개, 실패 {len(failed_docs)}개")
    print(f"⏱️  총 소요 시간: {duration_str}")
    print(f"{'='*60}\n")
    
    return {
        **state,
        "message": result_msg
    }


# =====================================
# 🎯 StateGraph 구성
# =====================================

def create_sync_graph() -> StateGraph:
    """Notion 동기화 StateGraph 생성"""
    
    # 그래프 빌더 초기화
    graph_builder = StateGraph(SyncAgentState)
    
    # 노드 추가 (8단계)
    graph_builder.add_node("setup", setup_environment_node)
    graph_builder.add_node("fetch_pages", fetch_notion_pages_node)
    graph_builder.add_node("fetch_content", fetch_page_content_node)
    graph_builder.add_node("classify", classify_documents_node)
    graph_builder.add_node("apply_tw", apply_technical_writing_node)
    graph_builder.add_node("save_mysql", save_to_mysql_node)
    graph_builder.add_node("embed_pinecone", embed_to_pinecone_node)
    graph_builder.add_node("generate_result", generate_result_message_node)
    
    # 엣지 연결 (실행 순서 정의)
    graph_builder.add_edge(START, "setup")
    graph_builder.add_edge("setup", "fetch_pages")
    graph_builder.add_edge("fetch_pages", "fetch_content")
    graph_builder.add_edge("fetch_content", "classify")
    graph_builder.add_edge("classify", "apply_tw")
    graph_builder.add_edge("apply_tw", "save_mysql")
    graph_builder.add_edge("save_mysql", "embed_pinecone")
    graph_builder.add_edge("embed_pinecone", "generate_result")
    graph_builder.add_edge("generate_result", END)
    
    # 그래프 컴파일
    return graph_builder.compile()


# 전역 그래프 인스턴스
sync_graph = create_sync_graph()


# =====================================
# 🎯 메인 동기화 함수 (@tool로 사용 가능)
# =====================================

@tool
async def sync_notion_to_database(config: RunnableConfig) -> dict:
    """
    이 도구는 오직 사용자 요청에 "동기화"라는 표현이 명시적으로 포함된 경우에만 실행해야 합니다.
    즉, 반드시 사용자 메시지 안에 "동기화", "sync", "노션 동기화", "전체 동기화", "싱크" 중 하나가 포함되어 있어야 합니다.

    Notion 워크스페이스의 모든 페이지를 가져와서 분류하고, 
    Technical Writing을 적용한 후 MySQL과 Pinecone에 저장합니다.
    
    Args:
        config: RunnableConfig (시스템에 의해 자동으로 주입됨)
    
    Returns:
        dict: 동기화 결과 (성공/실패 개수, 문서 목록, 메시지 등)
    """
    run_config = config.get("configurable", {})
    team_id = run_config.get("team_id")
    api_tokens = run_config.get("api_tokens", {})

    try:
        print(f"\n{'='*60}")
        print(f"🚀 Notion 동기화 시작 (team_id: {team_id})")
        print(f"{'='*60}\n")
        
        # StateGraph 실행
        result = await sync_graph.ainvoke({
            "team_id": team_id,
            "api_tokens": api_tokens,
            "pages": [],
            "synced_documents": [],
            "failed_documents": [],
            "message": ""
        })
        
        # 페이지가 없는 경우 처리
        if not result.get("pages") and not result.get("synced_documents"):
            print("⚠️ Notion에서 페이지를 찾을 수 없습니다.")
            sync_result = SyncResult(
                success_count=0,
                failed_count=0,
                synced_documents=[],
                failed_documents=[],
                message="⚠️ Notion에서 페이지를 찾을 수 없습니다."
            )
            return sync_result.model_dump()
        
        # SyncResult 객체 생성 후 딕셔너리로 변환
        sync_result = SyncResult(
            success_count=len(result["synced_documents"]),
            failed_count=len(set(result["failed_documents"])),
            synced_documents=[DocumentInfo(**doc) for doc in result["synced_documents"]],
            failed_documents=list(set(result["failed_documents"])),
            message=result["message"]
        )
        
        # 딕셔너리로 변환하여 반환 (JSON 직렬화 가능)
        return sync_result.model_dump()
        
    except Exception as e:
        print(f"\n❌ 동기화 중 오류 발생: {str(e)}\n")
        import traceback
        traceback.print_exc()
        
        sync_result = SyncResult(
            success_count=0,
            failed_count=0,
            synced_documents=[],
            failed_documents=[],
            message=f"❌ 동기화 중 오류 발생: {str(e)}"
        )
        return sync_result.model_dump()


# =====================================
# 🔄 LangGraph 노드 (호환성 유지)
# =====================================

async def sync_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    LangGraph용 Notion 동기화 노드 (호환성 유지)
    
    Args:
        state: LangGraph state (messages, team_id 등 포함)
    
    Returns:
        업데이트된 state
    """
    team_id = state.get("team_id", None)
    api_tokens = state.get("api_tokens", {})

    mock_config: RunnableConfig = {
        "configurable": {
            "team_id": team_id,
            "api_tokens": api_tokens
        }
    }

    result_dict = await sync_notion_to_database(config=mock_config)
    
    return {
        **state,
        "messages": state["messages"] + [AIMessage(content=result_dict["message"])],
        "sync_result": result_dict,
        "last_synced_at": datetime.now().isoformat()
    }
