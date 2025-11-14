import asyncio
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import Counter

from pinecone import Pinecone, ServerlessSpec
from langchain_upstage import UpstageEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter

from app.core.config import settings

# ======================================
# ⚙️ 설정 로드
# ======================================
PINECONE_API_KEY = settings.PINECONE_API_KEY
PINECONE_ENV = settings.PINECONE_ENVIRONMENT

if not PINECONE_API_KEY:
    raise ValueError("❌ PINECONE_API_KEY 환경 변수가 설정되지 않았습니다.")

# ======================================
# 🔵 지연 초기화를 위한 전역 변수
# ======================================
_embeddings_client: UpstageEmbeddings | None = None
_pinecone_client: Pinecone | None = None
_pinecone_indexes: Dict[str, Any] = {}  # team_id별 인덱스 캐싱

# BM25 IDF 캐싱 (문서 빈도 계산)
_bm25_idf_cache: Dict[str, Dict[str, float]] = {}  # {team_id: {term: idf_score}}

# ======================================
# 🚀 비동기 설정 함수
# ======================================
async def setup_pinecone_index(team_id: str):
    """
    team_id별로 Pinecone 인덱스를 초기화하는 함수.
    (모든 I/O를 비동기 스레드에서 실행)
    
    Args:
        team_id: 팀 ID (인덱스명 생성에 사용)
    """
    global _pinecone_client, _pinecone_indexes
    
    index_name = f"team-{team_id}"
    
    # 이미 초기화된 인덱스면 재사용
    if index_name in _pinecone_indexes:
        print(f"✅ Pinecone 인덱스 '{index_name}' 캐시 사용")
        return _pinecone_indexes[index_name]
    
    if _pinecone_client is None:
        print("🔵 [INIT] Pinecone 클라이언트 초기화...")
        _pinecone_client = Pinecone(api_key=PINECONE_API_KEY)
    
    # 동기 I/O를 별도 스레드에서 실행
    indexes_list = await asyncio.to_thread(_pinecone_client.list_indexes)
    indexes = [idx["name"] for idx in indexes_list]
    
    if index_name not in indexes:
        print(f"🆕 Pinecone 인덱스 '{index_name}' 생성 중...")
        print(f"⚙️  Metric: dotproduct (Sparse Vector 지원)")
        # 동기 I/O를 별도 스레드에서 실행
        await asyncio.to_thread(
            _pinecone_client.create_index,
            name=index_name,
            dimension=4096,
            metric="dotproduct",  # ✅ Sparse Vector 지원을 위해 dotproduct 사용
            spec=ServerlessSpec(cloud="aws", region=PINECONE_ENV),
        )
        print(f"✅ 인덱스 '{index_name}' 생성 완료")
    else:
        print(f"✅ Pinecone 인덱스 '{index_name}' 연결 확인됨")
    
    _pinecone_indexes[index_name] = _pinecone_client.Index(index_name)
    return _pinecone_indexes[index_name]

# ======================================
# 💡 클라이언트 접근자 (Getter)
# ======================================
def get_embeddings_client() -> UpstageEmbeddings:
    """Upstage Embeddings 클라이언트를 가져옵니다 (없으면 생성)."""
    global _embeddings_client
    if _embeddings_client is None:
        if not settings.UPSTAGE_API_KEY:
            raise ValueError("❌ UPSTAGE_API_KEY 환경 변수가 설정되지 않았습니다.")
        
        print("🔵 [INIT] Upstage Embeddings 클라이언트 초기화...")
        _embeddings_client = UpstageEmbeddings(
            model="solar-embedding-1-large",
            api_key=settings.UPSTAGE_API_KEY
        )
    return _embeddings_client

# ======================================
# 💡 Pinecone 인덱스 접근자 (Getter)
# ======================================
def get_pinecone_index(team_id: str) -> Any:
    """
    team_id에 해당하는 Pinecone 인덱스 핸들을 가져옵니다.
    
    Args:
        team_id: 팀 ID
        
    Returns:
        Pinecone 인덱스 핸들
    """
    global _pinecone_indexes
    index_name = f"team-{team_id}"
    
    if index_name not in _pinecone_indexes:
        raise RuntimeError(f"Pinecone 인덱스 '{index_name}'가 초기화되지 않았습니다. setup_pinecone_index()를 먼저 호출하세요.")
    return _pinecone_indexes[index_name]

# ======================================
# 📊 Sparse Vector (BM25) 유틸리티
# ======================================

def tokenize_korean(text: str) -> List[str]:
    """
    한국어 텍스트를 토큰화 (간단한 공백 기반)
    
    Args:
        text: 입력 텍스트
        
    Returns:
        토큰 리스트
    """
    import re
    
    # 특수문자 제거 및 소문자 변환
    text = re.sub(r'[^\w\s가-힣]', ' ', text)
    text = text.lower()
    
    # 공백 기준 분리 및 2글자 이상 토큰만 사용
    tokens = [token for token in text.split() if len(token) >= 2]
    
    return tokens


def create_sparse_vector_bm25(
    text: str,
    k1: float = 1.5,
    b: float = 0.75,
    avgdl: float = 100.0
) -> Dict[str, Any]:
    """
    텍스트를 BM25 기반 Sparse Vector로 변환
    
    Args:
        text: 입력 텍스트
        k1: BM25 k1 파라미터 (term frequency saturation)
        b: BM25 b 파라미터 (length normalization)
        avgdl: 평균 문서 길이
        
    Returns:
        {
            "indices": [hash1, hash2, ...],  # 토큰 해시값
            "values": [score1, score2, ...]  # BM25 점수
        }
    """
    tokens = tokenize_korean(text)
    
    if not tokens:
        return {"indices": [], "values": []}
    
    # 토큰 빈도 계산
    token_freq = Counter(tokens)
    doc_len = len(tokens)
    
    # BM25 점수 계산
    sparse_dict = {}
    
    for token, freq in token_freq.items():
        # 토큰을 해시값으로 변환 (Pinecone sparse vector는 정수 인덱스 사용)
        token_hash = abs(hash(token)) % (10**8)  # 0~99999999 범위
        
        # BM25 점수 계산 (IDF는 1.0으로 가정, 실제로는 전체 문서 통계 필요)
        idf = 1.0  # 간단한 구현
        
        # TF 부분 계산
        tf_component = (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * (doc_len / avgdl)))
        
        score = idf * tf_component
        sparse_dict[token_hash] = score
    
    # indices와 values로 분리 (점수 높은 순으로 정렬)
    sorted_items = sorted(sparse_dict.items(), key=lambda x: x[1], reverse=True)
    
    # 상위 100개만 사용 (Pinecone sparse vector 크기 제한)
    sorted_items = sorted_items[:100]
    
    indices = [item[0] for item in sorted_items]
    values = [float(item[1]) for item in sorted_items]
    
    return {
        "indices": indices,
        "values": values
    }


# ======================================
# 🧩 텍스트 분할 유틸
# ======================================
def split_text(text: str, doc_type: str = None) -> List[Dict[str, Any]]:
    """
    문서를 2단계로 분리하고 메타데이터와 함께 반환:
    1. MarkdownHeaderTextSplitter로 H1, H2 기준 분리
    2. RecursiveCharacterTextSplitter로 chunk_size=500, overlap=50으로 분리
    
    Returns:
        List[Dict]: [{"text": "청크 내용", "title": "H1", "subtitle": "H2"}, ...]
    """
    if not text.strip():
        return []

    # 1단계: Markdown 헤더 기준 분리 (H1, H2)
    headers_to_split_on = [
        ("#", "Header 1"),
        ("##", "Header 2"),
    ]
    
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False  # 헤더 유지
    )
    
    # Markdown 헤더 기준으로 분리
    try:
        md_header_splits = markdown_splitter.split_text(text)
    except Exception as e:
        print(f"⚠️ Markdown 헤더 분리 실패: {e}, RecursiveCharacterTextSplitter만 사용")
        md_header_splits = []
    
    # 2단계: 각 섹션을 RecursiveCharacterTextSplitter로 재분할
    # 한국어 문장 구분에 최적화된 separator
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=[
            "\n\n",      # 문단 구분
            "\n",        # 줄바꿈
            "다. ",      # 한국어 평서문
            "요. ",      # 한국어 존댓말
            "다.\n",     # 한국어 평서문 + 줄바꿈
            "요.\n",     # 한국어 존댓말 + 줄바꿈
            "? ",        # 물음표
            "! ",        # 느낌표
            ". ",        # 영어 문장
            " ",         # 공백
            "",          # 마지막 수단
        ],
    )
    
    final_chunks = []
    
    # Markdown 분리 결과가 있으면 각각을 다시 분할
    if md_header_splits:
        for doc in md_header_splits:
            # Document 객체에서 텍스트 추출 (헤더 포함)
            content = doc.page_content if hasattr(doc, 'page_content') else str(doc)
            
            # 메타데이터에서 H1, H2 추출
            metadata = doc.metadata if hasattr(doc, 'metadata') else {}
            h1_title = metadata.get("Header 1", "")
            h2_subtitle = metadata.get("Header 2", "")
            
            # 공백 정규화: 연속된 빈 줄을 최대 2개로 제한
            import re
            content = re.sub(r'\n{3,}', '\n\n', content)
            content = content.strip()
            
            # RecursiveCharacterTextSplitter로 재분할
            if content:
                sub_chunks = text_splitter.split_text(content)
                # 각 청크에 메타데이터 추가
                for chunk_text in sub_chunks:
                    final_chunks.append({
                        "text": chunk_text,
                        "title": h1_title,
                        "subtitle": h2_subtitle
                    })
    else:
        # Markdown 헤더가 없는 경우 바로 RecursiveCharacterTextSplitter 적용
        # 공백 정규화
        import re
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = text.strip()
        
        if text:
            sub_chunks = text_splitter.split_text(text)
            for chunk_text in sub_chunks:
                final_chunks.append({
                    "text": chunk_text,
                    "title": "",
                    "subtitle": ""
                })
    
    print(f"🪓 '{doc_type or '문서'}' → {len(final_chunks)}개 청크로 분리 완료 (Markdown 헤더 기준 + 500자 단위, 한국어 최적화)")
    return final_chunks

# ======================================
# 🧠 Embedding & Pinecone 저장 함수 (비동기)
# ======================================
async def embed_and_store(doc: Dict, team_id: str):
    """
    문서를 Pinecone에 임베딩하여 저장합니다. (비동기 처리)
    
    Args:
        doc: 저장할 문서 정보
        team_id: 팀 ID (인덱스 선택에 사용)
    """
    title = doc.get("title", "Untitled")
    
    try:
        # 인덱스 초기화 (없으면 생성)
        await setup_pinecone_index(team_id)
        
        embeddings = get_embeddings_client()
        index = get_pinecone_index(team_id)
        index_name = f"team-{team_id}"
    except ValueError as e:
        print(f"❌ [SKIP] '{title}' - {str(e)}")
        return None
    except Exception as e:
        print(f"❌ [SKIP] '{title}' - 초기화 실패: {str(e)}")
        return None
    
    category = doc.get("category", "미분류")
    text = doc.get("content", "")
    url = doc.get("source_url", "")
    source_type = doc.get("source_type", "unknown")
    source_updated_at = doc.get("source_updated_at", "")
    page_id = doc.get("page_id", "unknown")

    if not text.strip():
        print(f"⚠️ [SKIP] '{title}' 문서에 내용이 없습니다.")
        return None

    chunks = split_text(text, category)
    vectors_to_upsert = []

    for i, chunk_data in enumerate(chunks):
        try:
            chunk_text = chunk_data["text"]
            chunk_title = chunk_data["title"]
            chunk_subtitle = chunk_data["subtitle"]
            
            # 임베딩할 텍스트 구성: 메타데이터를 포함하여 임베딩 품질 향상
            text_to_embed = chunk_text
            if chunk_title or chunk_subtitle:
                # 헤더 정보를 포함하여 컨텍스트 강화
                header_context = []
                if chunk_title:
                    header_context.append(f"제목: {chunk_title}")
                if chunk_subtitle:
                    header_context.append(f"부제목: {chunk_subtitle}")
                text_to_embed = " | ".join(header_context) + "\n\n" + chunk_text
            
            # Dense Vector 생성 (기존)
            dense_vector = await asyncio.to_thread(embeddings.embed_query, text_to_embed)
            
            if not dense_vector or len(dense_vector) != 4096:
                print(f"⚠️ [EMBED WARN] 임베딩 실패 (chunk {i+1}, dim={len(dense_vector) if dense_vector else 0}) → 건너뜀")
                continue
            
            # Sparse Vector 생성 (BM25 기반)
            sparse_vector = create_sparse_vector_bm25(chunk_text)
            
            vector_id = f"{page_id}_{i}".replace(" ", "_")
            metadata = {
                "page_id": page_id,
                "doc_title": title,
                "category": category,
                "title": chunk_title,
                "subtitle": chunk_subtitle,
                "text": chunk_text,
                "source_type": source_type,
                "source_url": url,
                "source_updated_at": source_updated_at,
                "created_at": datetime.utcnow().isoformat(),
            }
            
            # Dense + Sparse Vector 함께 저장
            vector_data = {
                "id": vector_id,
                "values": dense_vector,
                "metadata": metadata
            }
            
            # Sparse vector가 있으면 추가
            if sparse_vector["indices"]:
                vector_data["sparse_values"] = sparse_vector
            
            vectors_to_upsert.append(vector_data)

        except Exception as e:
            print(f"❌ [EMBED ERROR] chunk {i+1} 실패: {e}")

    if vectors_to_upsert:
        try:
            print(f"📦 Pinecone에 {len(vectors_to_upsert)}개 벡터 업서트 중...")
            # 동기 I/O를 별도 스레드에서 실행
            await asyncio.to_thread(index.upsert, vectors=vectors_to_upsert)
            
            await asyncio.sleep(0.5) # flush 대기
            print(f"✅ '{title}' 문서 저장 완료 ({len(vectors_to_upsert)}개 청크)")
        except Exception as e:
            print(f"❌ [UPSERT ERROR] Pinecone 저장 실패: {e}")
    else:
        print(f"⚠️ [SKIP] '{title}' 저장할 벡터 없음")

    return {"title": title, "index_name": index_name, "chunks": len(vectors_to_upsert)}

# ======================================
# 🔍 검색 (비동기)
# ======================================
async def search_similar(query: str, team_id: str, top_k: int = 5):
    """
    쿼리 문장과 유사한 벡터를 Pinecone에서 검색 (Dense only, 호환성 유지)
    
    Args:
        query: 검색 쿼리
        team_id: 팀 ID (인덱스 선택에 사용)
        top_k: 반환할 최대 결과 수
    """
    # 인덱스 초기화 (없으면 생성)
    await setup_pinecone_index(team_id)
    
    embeddings = get_embeddings_client()
    index = get_pinecone_index(team_id)
    
    # 동기 I/O를 별도 스레드에서 실행
    query_vector = await asyncio.to_thread(embeddings.embed_query, query)

    try:
        # 동기 I/O를 별도 스레드에서 실행
        res = await asyncio.to_thread(
            index.query,
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
        )

        print(f"\n🔎 '{query}'와 유사한 문서 {len(res['matches'])}개 발견:")
        for match in res["matches"]:
            meta = match["metadata"]
            print(f"  📄 {meta.get('title')} ({meta.get('type')}) → score={match['score']:.3f}")
        return res

    except Exception as e:
        print(f"❌ [QUERY ERROR] 검색 실패: {e}")
        return None


# ======================================
# 🧾 인덱스 상태 점검 함수 (비동기)
# ======================================
async def check_index_status(team_id: str):
    """
    현재 인덱스의 벡터 개수 및 상태 확인 (비동기 처리)
    
    Args:
        team_id: 팀 ID (인덱스 선택에 사용)
    """
    # 인덱스 초기화 (없으면 생성)
    await setup_pinecone_index(team_id)
    
    index = get_pinecone_index(team_id)
    
    # 동기 I/O를 별도 스레드에서 실행
    stats = await asyncio.to_thread(index.describe_index_stats)
    
    count = stats.get("total_vector_count", 0)
    print(f"📊 현재 저장된 벡터 수: {count}")
    return stats

