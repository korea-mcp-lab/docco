"""
Pinecone에 저장된 Dense + Sparse 벡터 확인 스크립트

사용법:
    python test_pinecone_vectors.py --team-id <팀ID>
"""

import asyncio
import sys
from pathlib import Path

# 프로젝트 루트를 sys.path에 추가
sys.path.insert(0, str(Path(__file__).parent))

from app.core.agents.sync_utils.embeddings_pinecone import (
    setup_pinecone_index,
    get_pinecone_index,
    check_index_status
)


async def inspect_vectors(team_id: str, sample_size: int = 3):
    """
    Pinecone 인덱스에서 샘플 벡터들을 가져와서 Dense + Sparse 정보 확인
    
    Args:
        team_id: 팀 ID
        sample_size: 확인할 샘플 벡터 개수
    """
    print(f"\n{'='*60}")
    print(f"🔍 Pinecone 벡터 저장 상태 점검 (team-{team_id})")
    print(f"{'='*60}\n")
    
    # 1. 인덱스 초기화 및 상태 확인
    await setup_pinecone_index(team_id)
    stats = await check_index_status(team_id)
    
    total_vectors = stats.get("total_vector_count", 0)
    
    if total_vectors == 0:
        print("⚠️ 인덱스에 저장된 벡터가 없습니다.")
        return
    
    print(f"\n📊 인덱스 통계:")
    print(f"  - 전체 벡터 수: {total_vectors}")
    print(f"  - 차원: {stats.get('dimension', 'N/A')}")
    print(f"  - 네임스페이스: {list(stats.get('namespaces', {}).keys())}")
    
    # 2. 샘플 벡터 가져오기 (쿼리로 검색)
    index = get_pinecone_index(team_id)
    
    print(f"\n{'='*60}")
    print(f"📋 샘플 벡터 {sample_size}개 상세 정보:")
    print(f"{'='*60}\n")
    
    try:
        # 더미 벡터로 쿼리해서 샘플 가져오기
        import random
        dummy_vector = [random.random() for _ in range(4096)]
        
        result = await asyncio.to_thread(
            index.query,
            vector=dummy_vector,
            top_k=sample_size,
            include_metadata=True,
            include_values=True  # Dense vector 값도 포함
        )
        
        for i, match in enumerate(result.get("matches", []), 1):
            print(f"\n{'─'*60}")
            print(f"벡터 #{i}")
            print(f"{'─'*60}")
            
            # 기본 정보
            print(f"📌 ID: {match['id']}")
            print(f"📊 유사도 점수: {match.get('score', 0):.4f}")
            
            # Dense Vector 정보
            dense_values = match.get('values', [])
            print(f"\n🔵 Dense Vector:")
            print(f"  - 차원: {len(dense_values)}")
            print(f"  - 샘플 값 (처음 5개): {dense_values[:5]}")
            print(f"  - 범위: [{min(dense_values):.6f}, {max(dense_values):.6f}]")
            
            # Sparse Vector 정보
            sparse_values = match.get('sparse_values', None)
            if sparse_values:
                print(f"\n🟡 Sparse Vector (BM25):")
                indices = sparse_values.get('indices', [])
                values = sparse_values.get('values', [])
                print(f"  - 토큰 개수: {len(indices)}")
                print(f"  - 인덱스 샘플 (처음 5개): {indices[:5]}")
                print(f"  - 점수 샘플 (처음 5개): {[f'{v:.4f}' for v in values[:5]]}")
                if values:
                    print(f"  - 점수 범위: [{min(values):.4f}, {max(values):.4f}]")
            else:
                print(f"\n⚠️ Sparse Vector: 없음")
            
            # 메타데이터
            metadata = match.get('metadata', {})
            print(f"\n📄 메타데이터:")
            print(f"  - 문서 제목: {metadata.get('doc_title', 'N/A')}")
            print(f"  - 카테고리: {metadata.get('category', 'N/A')}")
            print(f"  - 제목: {metadata.get('title', 'N/A')}")
            print(f"  - 부제목: {metadata.get('subtitle', 'N/A')}")
            print(f"  - 텍스트 (앞 100자): {metadata.get('text', '')[:100]}...")
            print(f"  - 소스 타입: {metadata.get('source_type', 'N/A')}")
            print(f"  - 생성일: {metadata.get('created_at', 'N/A')}")
        
        # 3. Sparse Vector 통계
        print(f"\n{'='*60}")
        print(f"📈 전체 Sparse Vector 통계:")
        print(f"{'='*60}\n")
        
        vectors_with_sparse = sum(1 for m in result.get("matches", []) if m.get('sparse_values'))
        print(f"  - Sparse Vector 포함 벡터: {vectors_with_sparse}/{len(result.get('matches', []))}")
        
        if vectors_with_sparse > 0:
            print(f"  ✅ Dense + Sparse 하이브리드 저장 확인됨!")
        else:
            print(f"  ⚠️ Sparse Vector가 저장되지 않았습니다.")
    
    except Exception as e:
        print(f"❌ 벡터 조회 실패: {e}")
        import traceback
        traceback.print_exc()


async def fetch_by_id(team_id: str, vector_id: str):
    """
    특정 벡터 ID로 직접 조회
    
    Args:
        team_id: 팀 ID
        vector_id: 벡터 ID
    """
    await setup_pinecone_index(team_id)
    index = get_pinecone_index(team_id)
    
    print(f"\n{'='*60}")
    print(f"🔍 벡터 ID로 직접 조회: {vector_id}")
    print(f"{'='*60}\n")
    
    try:
        result = await asyncio.to_thread(
            index.fetch,
            ids=[vector_id]
        )
        
        vectors = result.get('vectors', {})
        
        if not vectors:
            print(f"⚠️ ID '{vector_id}'를 찾을 수 없습니다.")
            return
        
        vector_data = vectors.get(vector_id)
        
        print(f"📌 ID: {vector_id}")
        
        # Dense Vector
        dense_values = vector_data.get('values', [])
        print(f"\n🔵 Dense Vector:")
        print(f"  - 차원: {len(dense_values)}")
        print(f"  - 샘플 값: {dense_values[:5]}")
        
        # Sparse Vector
        sparse_values = vector_data.get('sparse_values')
        if sparse_values:
            print(f"\n🟡 Sparse Vector:")
            print(f"  - 토큰 개수: {len(sparse_values.get('indices', []))}")
            print(f"  - 인덱스 샘플: {sparse_values.get('indices', [])[:5]}")
            print(f"  - 점수 샘플: {sparse_values.get('values', [])[:5]}")
        else:
            print(f"\n⚠️ Sparse Vector: 없음")
        
        # 메타데이터
        metadata = vector_data.get('metadata', {})
        print(f"\n📄 메타데이터:")
        for key, value in metadata.items():
            if key == 'text':
                print(f"  - {key}: {str(value)[:100]}...")
            else:
                print(f"  - {key}: {value}")
    
    except Exception as e:
        print(f"❌ 조회 실패: {e}")


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Pinecone 벡터 저장 상태 확인")
    parser.add_argument("--team-id", required=True, help="팀 ID")
    parser.add_argument("--sample-size", type=int, default=3, help="확인할 샘플 벡터 개수")
    parser.add_argument("--vector-id", help="특정 벡터 ID로 직접 조회")
    
    args = parser.parse_args()
    
    if args.vector_id:
        await fetch_by_id(args.team_id, args.vector_id)
    else:
        await inspect_vectors(args.team_id, args.sample_size)


if __name__ == "__main__":
    asyncio.run(main())
