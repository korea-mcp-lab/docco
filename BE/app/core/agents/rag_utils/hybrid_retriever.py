"""
Pinecone 하이브리드 검색 (Dense + Sparse + Metadata Ranking)

Pinecone의 Sparse Vector를 활용하여 Dense(벡터) + Sparse(키워드) 검색을 수행하고
메타데이터로 최종 랭킹을 적용합니다.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from .pinecone_search import search_hybrid
from .metadata_ranker import rerank_by_metadata


class HybridSearchResult(BaseModel):
    """하이브리드 검색 결과"""
    id: str
    title: str
    doc_type: str
    content: str
    url: str
    score: float
    final_score: float
    source: str = "hybrid"  # Pinecone Hybrid Search
    score_breakdown: Dict[str, float] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class HybridRetriever:
    """
    Pinecone 하이브리드 검색 시스템
    
    Pinecone의 Dense + Sparse 벡터를 활용하여 의미적 유사도와 키워드 매칭을 결합하고,
    메타데이터 기반 리랭킹으로 최종 결과를 제공합니다.
    """
    
    def __init__(
        self,
        alpha: float = 0.6,  # Dense vector weight
        recency_weight: float = 0.3,
        popularity_weight: float = 0.2,
        similarity_weight: float = 0.5
    ):
        """
        Args:
            alpha: Dense vector 가중치 (0~1, Sparse는 1-alpha)
            recency_weight: 최신성 가중치
            popularity_weight: 인기도 가중치
            similarity_weight: 유사도 가중치
        """
        self.alpha = alpha
        self.recency_weight = recency_weight
        self.popularity_weight = popularity_weight
        self.similarity_weight = similarity_weight
    
    async def search(
        self,
        query: str,
        team_id: int,
        db: Optional[AsyncSession] = None,
        top_k: int = 10,
        alpha: Optional[float] = None
    ) -> List[HybridSearchResult]:
        """
        Pinecone 하이브리드 검색 실행
        
        Args:
            query: 검색 쿼리
            team_id: 팀 ID
            db: 데이터베이스 세션 (메타데이터 조회용, 옵셔널)
            top_k: 최종 반환할 문서 수
            alpha: Dense 벡터 가중치 (None이면 self.alpha 사용)
        
        Returns:
            List[HybridSearchResult]: 검색 결과
        """
        print(f"\n{'='*60}")
        print(f"🔍 [Hybrid] Pinecone 하이브리드 검색 시작")
        print(f"{'='*60}")
        print(f"📝 쿼리: {query}")
        print(f"🏢 Team ID: {team_id}")
        print(f"⚙️  Alpha: {alpha or self.alpha} (Dense weight)\n")
        
        # 1. Pinecone 하이브리드 검색 (Dense + Sparse)
        print(f"🔍 [1/2] Pinecone Dense+Sparse 검색...")
        
        search_results = await search_hybrid(
            query=query,
            team_id=team_id,
            top_k=top_k * 2,  # 더 많이 가져와서 리랭킹
            alpha=alpha or self.alpha
        )
        
        if not search_results:
            print(f"⚠️ [Hybrid] 검색 결과 없음\n")
            return []
        
        print(f"✅ [1/2] 완료: {len(search_results)}개 문서")
        
        # 2. 메타데이터 기반 리랭킹
        print(f"🔄 [2/2] 메타데이터 리랭킹...")
        
        # Pinecone 결과를 rerank 형식으로 변환
        results_for_rerank = []
        for result in search_results:
            results_for_rerank.append({
                "id": result["id"],
                "score": result["score"],
                "metadata": result["metadata"]
            })
        
        reranked = rerank_by_metadata(
            results=results_for_rerank,
            recency_weight=self.recency_weight,
            popularity_weight=self.popularity_weight,
            similarity_weight=self.similarity_weight
        )
        
        # 상위 top_k개만 선택
        final_results = []
        for idx, result in enumerate(reranked[:top_k], 1):
            metadata = result["metadata"]
            
            hybrid_result = HybridSearchResult(
                id=result["id"],
                title=metadata.get("title", "(제목 없음)"),
                doc_type=metadata.get("type", "미분류"),
                content=metadata.get("text", ""),
                url=metadata.get("url", "N/A"),
                score=result["score"],
                final_score=result["final_score"],
                source="hybrid",
                score_breakdown=result.get("score_breakdown", {}),
                metadata=metadata
            )
            
            final_results.append(hybrid_result)
            
            print(f"  ✓ [{idx}/{top_k}] {hybrid_result.title[:40]} "
                  f"(score: {hybrid_result.final_score:.3f})")
        
        print(f"✅ [2/2] 완료: 최종 {len(final_results)}개 문서 선정")
        print(f"{'='*60}\n")
        
        return final_results


# 전역 retriever 인스턴스
_hybrid_retriever: Optional[HybridRetriever] = None


def get_hybrid_retriever(
    alpha: float = 0.6,
    recency_weight: float = 0.3,
    popularity_weight: float = 0.2,
    similarity_weight: float = 0.5
) -> HybridRetriever:
    """
    하이브리드 리트리버 싱글톤 반환
    
    Args:
        alpha: Dense vector 가중치 (0~1)
        recency_weight: 최신성 가중치
        popularity_weight: 인기도 가중치
        similarity_weight: 유사도 가중치
    
    Returns:
        HybridRetriever: 하이브리드 리트리버 인스턴스
    """
    global _hybrid_retriever
    
    if _hybrid_retriever is None:
        _hybrid_retriever = HybridRetriever(
            alpha=alpha,
            recency_weight=recency_weight,
            popularity_weight=popularity_weight,
            similarity_weight=similarity_weight
        )
    
    return _hybrid_retriever


async def hybrid_search(
    query: str,
    team_id: int,
    db: Optional[AsyncSession] = None,
    top_k: int = 10,
    alpha: Optional[float] = None
) -> List[HybridSearchResult]:
    """
    하이브리드 검색 편의 함수
    
    Args:
        query: 검색 쿼리
        team_id: 팀 ID
        db: 데이터베이스 세션 (옵셔널)
        top_k: 반환할 문서 수
        alpha: Dense 벡터 가중치
    
    Returns:
        List[HybridSearchResult]: 검색 결과
    """
    retriever = get_hybrid_retriever()
    return await retriever.search(
        query=query,
        team_id=team_id,
        db=db,
        top_k=top_k,
        alpha=alpha
    )
