import asyncio
from datetime import datetime
from typing import Dict, List, Any
from pinecone import Pinecone, ServerlessSpec
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.core.config import get_setting

# ======================================
# ⚙️ 설정 로드
# ======================================
settings = get_setting()

PINECONE_API_KEY = settings.PINECONE_API_KEY
PINECONE_ENV = settings.PINECONE_ENVIRONMENT
INDEX_NAME = settings.PINECONE_INDEX_NAME

if not PINECONE_API_KEY:
    raise ValueError("❌ PINECONE_API_KEY 환경 변수가 설정되지 않았습니다.")

# ======================================
# 🔵 지연 초기화를 위한 전역 변수
# ======================================
_embeddings_client: OpenAIEmbeddings | None = None
_pinecone_client: Pinecone | None = None
_pinecone_index: Any | None = None

# ======================================
# 🚀 비동기 설정 함수
# ======================================
async def setup_pinecone_index():
    """
    FastAPI 'lifespan'에서 호출할 인덱스 초기화 함수.
    (모든 I/O를 비동기 스레드에서 실행)
    """
    global _pinecone_client, _pinecone_index
    
    if _pinecone_client is None:
        print("🔵 [INIT] Pinecone 클라이언트 초기화...")
        _pinecone_client = Pinecone(api_key=PINECONE_API_KEY)
    
    # 동기 I/O를 별도 스레드에서 실행
    indexes_list = await asyncio.to_thread(_pinecone_client.list_indexes)
    indexes = [idx["name"] for idx in indexes_list]
    
    if INDEX_NAME not in indexes:
        print(f"🆕 Pinecone 인덱스 '{INDEX_NAME}' 생성 중...")
        # 동기 I/O를 별도 스레드에서 실행
        await asyncio.to_thread(
            _pinecone_client.create_index,
            name=INDEX_NAME,
            dimension=3072,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region=PINECONE_ENV),
        )
        print(f"✅ 인덱스 '{INDEX_NAME}' 생성 완료")
    else:
        print(f"✅ Pinecone 인덱스 '{INDEX_NAME}' 연결 확인됨")
    
    _pinecone_index = _pinecone_client.Index(INDEX_NAME)

# ======================================
# 💡 클라이언트 접근자 (Getter)
# ======================================
def get_embeddings_client() -> OpenAIEmbeddings:
    """OpenAI Embeddings 클라이언트를 가져옵니다 (없으면 생성)."""
    global _embeddings_client
    if _embeddings_client is None:
        print("🔵 [INIT] OpenAI Embeddings 클라이언트 초기화...")
        _embeddings_client = OpenAIEmbeddings(
            model="text-embedding-3-large",
            api_key=settings.OPENAI_API_KEY,   
            base_url=settings.OPENAI_API_BASE 
        )
    return _embeddings_client

def get_pinecone_index() -> Any: # 수정된 타입 힌트
    """Pinecone 인덱스 핸들을 가져옵니다."""
    global _pinecone_index
    if _pinecone_index is None:
         raise RuntimeError("Pinecone 인덱스가 초기화되지 않았습니다. FastAPI lifespan을 확인하세요.")
    return _pinecone_index

# ======================================
# 🧩 텍스트 분할 유틸
# ======================================
def split_text(text: str, doc_type: str = None) -> List[str]:
    """문서를 의미 단위로 분리"""
    if not text.strip():
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=150,
        separators=["\n\n", "\n", ".", " "],
    )
    chunks = splitter.split_text(text)
    print(f"🪓 '{doc_type or '문서'}' → {len(chunks)}개 청크로 분리 완료")
    return chunks

# ======================================
# 🧠 Embedding & Pinecone 저장 함수 (비동기)
# ======================================
async def embed_and_store(doc: Dict):
    """
    문서를 Pinecone에 임베딩하여 저장합니다. (비동기 처리)
    """
    embeddings = get_embeddings_client()
    index = get_pinecone_index()

    title = doc.get("title", "Untitled")
    doc_type = doc.get("doc_type", "미분류")
    text = doc.get("summary", "")
    url = doc.get("url", "")
    source = doc.get("source", "unknown")
    page_id = doc.get("page_id", "unknown")

    if not text.strip():
        print(f"⚠️ [SKIP] '{title}' 문서에 내용이 없습니다.")
        return None

    chunks = split_text(text, doc_type)
    vectors_to_upsert = []

    for i, chunk in enumerate(chunks):
        try:
            # 동기 I/O를 별도 스레드에서 실행
            vector = await asyncio.to_thread(embeddings.embed_query, chunk)
            
            if not vector or len(vector) != 3072:
                print(f"⚠️ [EMBED WARN] 임베딩 실패 (chunk {i+1}, dim={len(vector) if vector else 0}) → 건너뜀")
                continue
            
            vector_id = f"{page_id}_{i}".replace(" ", "_")
            metadata = {
                "page_id": page_id, "title": title, "type": doc_type, "url": url,
                "source": source, "text": chunk, "chunk_index": i, "chunk_total": len(chunks),
                "last_edited": doc.get("last_edited_time", ""),
                "created_at": datetime.utcnow().isoformat(),
            }
            vectors_to_upsert.append({"id": vector_id, "values": vector, "metadata": metadata})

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

    return {"title": title, "index_name": INDEX_NAME, "chunks": len(vectors_to_upsert)}

# ======================================
# 🔍 검색 (비동기)
# ======================================
async def search_similar(query: str, top_k: int = 5):
    """쿼리 문장과 유사한 벡터를 Pinecone에서 검색 (비동기 처리)"""
    embeddings = get_embeddings_client()
    index = get_pinecone_index()
    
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
async def check_index_status():
    """현재 인덱스의 벡터 개수 및 상태 확인 (비동기 처리)"""
    index = get_pinecone_index()
    
    # 동기 I/O를 별도 스레드에서 실행
    stats = await asyncio.to_thread(index.describe_index_stats)
    
    count = stats.get("total_vector_count", 0)
    print(f"📊 현재 저장된 벡터 수: {count}")
    return stats