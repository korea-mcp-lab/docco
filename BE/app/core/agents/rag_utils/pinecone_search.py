"""
Pinecone 하이브리드 검색 모듈
Dense + Sparse Vector를 활용한 검색 기능
"""
import asyncio
from typing import List, Dict, Any

from app.core.agents.sync_utils.embeddings_pinecone import (
    setup_pinecone_index,
    get_embeddings_client,
    get_pinecone_index,
    create_sparse_vector_bm25
)


async def search_hybrid(
    query: str,
    team_id: str,
    top_k: int = 10,
    alpha: float = 0.6
) -> List[Dict[str, Any]]:
    """
    Pinecone Hybrid Search (Dense + Sparse)
    
    Args:
        query: 검색 쿼리
        team_id: 팀 ID
        top_k: 반환할 문서 수
        alpha: Dense vector 가중치 (0~1)
               - 1.0: 100% Dense (순수 벡터 검색)
               - 0.6: 60% Dense + 40% Sparse (권장)
               - 0.5: 50% Dense + 50% Sparse (균형)
               - 0.0: 100% Sparse (순수 키워드 검색)
    
    Returns:
        [
            {
                "id": "doc_123_0",
                "score": 0.85,
                "metadata": {
                    "doc_title": "프로젝트 일정",
                    "text": "...",
                    "category": "회의록",
                    ...
                }
            }
        ]
    """
    try:
        print(f"\n{'='*60}")
        print(f"🔍 [Pinecone Hybrid] 검색 시작")
        print(f"{'='*60}")
        print(f"📝 Query: {query}")
        print(f"🏢 Team ID: {team_id}")
        print(f"⚙️  Alpha: {alpha} (Dense {alpha*100:.0f}% + Sparse {(1-alpha)*100:.0f}%)")
        
        # 인덱스 초기화
        await setup_pinecone_index(team_id)
        
        embeddings = get_embeddings_client()
        index = get_pinecone_index(team_id)
        
        # 1. Dense Vector 생성
        print(f"  [1/3] Dense vector 생성 중...")
        dense_vector = await asyncio.to_thread(embeddings.embed_query, query)
        print(f"  ✅ Dense vector 생성 완료 (dim: {len(dense_vector)})")
        
        # 2. Sparse Vector 생성
        print(f"  [2/3] Sparse vector 생성 중...")
        sparse_vector = create_sparse_vector_bm25(query)
        print(f"  ✅ Sparse vector 생성 완료 (tokens: {len(sparse_vector['indices'])})")
        
        # 3. Hybrid Search 실행
        print(f"  [3/3] Pinecone 하이브리드 검색 중...")
        
        query_params = {
            "vector": dense_vector,
            "top_k": top_k,
            "include_metadata": True,
        }
        
        # Sparse vector가 있으면 추가
        if sparse_vector["indices"]:
            query_params["sparse_vector"] = sparse_vector
        
        # Pinecone v3.0+ 에서는 alpha 파라미터 지원
        try:
            res = await asyncio.to_thread(
                index.query,
                **query_params,
                alpha=alpha  # Dense/Sparse 가중치 조절
            )
            print(f"  ✅ Alpha 파라미터 적용됨 (alpha={alpha})")
        except TypeError:
            # alpha 파라미터 미지원 시 기본 쿼리
            print(f"  ⚠️  Alpha 파라미터 미지원 (Pinecone 버전 확인 필요)")
            res = await asyncio.to_thread(
                index.query,
                **query_params
            )
        
        # 4. 결과 포맷팅
        results = []
        for match in res.get("matches", []):
            results.append({
                "id": match["id"],
                "score": float(match["score"]),
                "metadata": match.get("metadata", {})
            })
        
        print(f"✅ [Pinecone Hybrid] {len(results)}개 문서 발견")
        print(f"{'='*60}\n")
        
        return results
        
    except Exception as e:
        print(f"❌ [Pinecone Hybrid] 검색 실패: {e}")
        import traceback
        traceback.print_exc()
        return []


async def search_dense_only(
    query: str,
    team_id: str,
    top_k: int = 10
) -> List[Dict[str, Any]]:
    """
    순수 Dense Vector 검색 (호환성 유지)
    
    Args:
        query: 검색 쿼리
        team_id: 팀 ID
        top_k: 반환할 문서 수
    
    Returns:
        검색 결과 리스트
    """
    try:
        # 인덱스 초기화
        await setup_pinecone_index(team_id)
        
        embeddings = get_embeddings_client()
        index = get_pinecone_index(team_id)
        
        # Dense Vector만 생성
        query_vector = await asyncio.to_thread(embeddings.embed_query, query)
        
        # Dense 검색
        res = await asyncio.to_thread(
            index.query,
            vector=query_vector,
            top_k=top_k,
            include_metadata=True,
        )
        
        # 결과 포맷팅
        results = []
        for match in res.get("matches", []):
            results.append({
                "id": match["id"],
                "score": float(match["score"]),
                "metadata": match.get("metadata", {})
            })
        
        print(f"🔍 [Dense Only] {len(results)}개 문서 발견")
        
        return results
        
    except Exception as e:
        print(f"❌ [Dense Only] 검색 실패: {e}")
        return []
