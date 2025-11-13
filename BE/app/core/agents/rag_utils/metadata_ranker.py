"""
메타데이터 기반 리랭킹
최신성(created_at, updated_at)과 인기성(조회수)을 고려한 점수 재조정
"""
from typing import List, Dict, Any
from datetime import datetime, timedelta
import math


class MetadataRanker:
    """메타데이터 기반 리랭커"""
    
    def __init__(
        self,
        recency_weight: float = 0.3,
        popularity_weight: float = 0.2,
        similarity_weight: float = 0.5
    ):
        """
        Args:
            recency_weight: 최신성 가중치 (0~1)
            popularity_weight: 인기도 가중치 (0~1)
            similarity_weight: 유사도 가중치 (0~1)
        """
        self.recency_weight = recency_weight
        self.popularity_weight = popularity_weight
        self.similarity_weight = similarity_weight
        
        # 가중치 합이 1이 되도록 정규화
        total = recency_weight + popularity_weight + similarity_weight
        self.recency_weight /= total
        self.popularity_weight /= total
        self.similarity_weight /= total
    
    def calculate_recency_score(self, created_at: str, updated_at: str = None) -> float:
        """
        최신성 점수 계산 (0~1)
        최근 문서일수록 높은 점수
        
        Args:
            created_at: 생성 시간 (ISO format)
            updated_at: 수정 시간 (ISO format, 옵션)
        
        Returns:
            float: 최신성 점수 (0~1)
        """
        try:
            # 수정 시간이 있으면 우선, 없으면 생성 시간 사용
            time_str = updated_at if updated_at else created_at
            if not time_str:
                return 0.5  # 기본값
            
            doc_time = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            now = datetime.now(doc_time.tzinfo)
            
            # 경과 일수 계산
            days_ago = (now - doc_time).days
            
            # 지수 감쇠 함수 사용 (90일 반감기)
            # score = e^(-days_ago / 90)
            decay_rate = 90
            score = math.exp(-days_ago / decay_rate)
            
            return min(max(score, 0.0), 1.0)
            
        except Exception as e:
            print(f"⚠️ [Ranker] 최신성 점수 계산 오류: {e}")
            return 0.5
    
    def calculate_popularity_score(self, views: int, max_views: int = 1000) -> float:
        """
        인기도 점수 계산 (0~1)
        조회수 기반, 로그 스케일 적용
        
        Args:
            views: 조회수
            max_views: 최대 조회수 (정규화 기준)
        
        Returns:
            float: 인기도 점수 (0~1)
        """
        if views <= 0:
            return 0.0
        
        # 로그 스케일 적용 (1 + log10(views))
        score = (1 + math.log10(views)) / (1 + math.log10(max_views))
        
        return min(max(score, 0.0), 1.0)
    
    def normalize_score(self, score: float, min_score: float, max_score: float) -> float:
        """
        점수 정규화 (0~1)
        
        Args:
            score: 정규화할 점수
            min_score: 최소값
            max_score: 최대값
        
        Returns:
            float: 정규화된 점수 (0~1)
        """
        if max_score == min_score:
            return 0.5
        
        normalized = (score - min_score) / (max_score - min_score)
        return min(max(normalized, 0.0), 1.0)
    
    def rerank(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        메타데이터 기반 리랭킹
        
        Args:
            results: 검색 결과 리스트
                - score: 원본 유사도/BM25 점수
                - metadata: 메타데이터 (created_at, updated_at, views 등)
        
        Returns:
            List[Dict]: 리랭킹된 결과 (final_score 추가)
        """
        if not results:
            return []
        
        print(f"🔄 [Ranker] 리랭킹 시작... ({len(results)}개 문서)")
        
        # 1. 원본 점수 정규화
        scores = [r["score"] for r in results]
        min_score = min(scores) if scores else 0
        max_score = max(scores) if scores else 1
        
        # 2. 각 결과에 대해 종합 점수 계산
        for result in results:
            metadata = result.get("metadata", {})
            
            # 정규화된 유사도 점수
            sim_score = self.normalize_score(result["score"], min_score, max_score)
            
            # 최신성 점수
            recency_score = self.calculate_recency_score(
                metadata.get("created_at", ""),
                metadata.get("updated_at")
            )
            
            # 인기도 점수
            views = metadata.get("views", 0)
            popularity_score = self.calculate_popularity_score(views)
            
            # 가중 평균으로 최종 점수 계산
            final_score = (
                self.similarity_weight * sim_score +
                self.recency_weight * recency_score +
                self.popularity_weight * popularity_score
            )
            
            # 결과에 추가
            result["final_score"] = final_score
            result["score_breakdown"] = {
                "similarity": sim_score,
                "recency": recency_score,
                "popularity": popularity_score
            }
        
        # 3. final_score 기준 정렬
        reranked = sorted(results, key=lambda x: x["final_score"], reverse=True)
        
        print(f"✅ [Ranker] 리랭킹 완료")
        
        return reranked


# 전역 ranker 인스턴스
_metadata_ranker: MetadataRanker = None


def get_metadata_ranker(
    recency_weight: float = 0.3,
    popularity_weight: float = 0.2,
    similarity_weight: float = 0.5
) -> MetadataRanker:
    """
    메타데이터 랭커 싱글톤 반환
    
    Args:
        recency_weight: 최신성 가중치
        popularity_weight: 인기도 가중치
        similarity_weight: 유사도 가중치
    
    Returns:
        MetadataRanker: 랭커 인스턴스
    """
    global _metadata_ranker
    
    if _metadata_ranker is None:
        _metadata_ranker = MetadataRanker(
            recency_weight=recency_weight,
            popularity_weight=popularity_weight,
            similarity_weight=similarity_weight
        )
    
    return _metadata_ranker


def rerank_by_metadata(
    results: List[Dict[str, Any]],
    recency_weight: float = 0.3,
    popularity_weight: float = 0.2,
    similarity_weight: float = 0.5
) -> List[Dict[str, Any]]:
    """
    메타데이터 기반 리랭킹 (간편 인터페이스)
    
    Args:
        results: 검색 결과
        recency_weight: 최신성 가중치
        popularity_weight: 인기도 가중치
        similarity_weight: 유사도 가중치
    
    Returns:
        List[Dict]: 리랭킹된 결과
    """
    ranker = get_metadata_ranker(recency_weight, popularity_weight, similarity_weight)
    return ranker.rerank(results)
