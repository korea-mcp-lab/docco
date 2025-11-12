import os
from datetime import datetime, timezone
import pymysql
from pinecone import Pinecone, ServerlessSpec
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langchain_upstage import UpstageEmbeddings
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 설정
MYSQL_CONFIG = {
    'host': os.getenv('MYSQL_HOST', 'localhost'),
    'port': int(os.getenv('MYSQL_PORT', 3306)),
    'user': os.getenv('MYSQL_USER', 'root'),
    'password': os.getenv('MYSQL_PASSWORD'),
    'database': os.getenv('MYSQL_DATABASE', 'your_database')
}

PINECONE_API_KEY = os.getenv('PINECONE_API_KEY')
UPSTAGE_API_KEY = os.getenv('UPSTAGE_API_KEY')


def get_team_ids_from_db():
    """MySQL DB에서 teams 테이블의 team_id 가져오기"""
    try:
        connection = pymysql.connect(**MYSQL_CONFIG)
        cursor = connection.cursor()
        
        cursor.execute("SELECT team_id FROM teams")
        team_ids = [row[0] for row in cursor.fetchall()]
        
        cursor.close()
        connection.close()
        
        return team_ids
    except Exception as e:
        print(f"DB 연결 오류: {e}")
        return []


def create_pinecone_index(team_id):
    """Pinecone index 생성 (index name = team_id, dimension=4096, metric=cosine)"""
    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        index_name = str(team_id)
        
        # 이미 존재하는 인덱스인지 확인
        existing_indexes = pc.list_indexes().names()
        
        if index_name not in existing_indexes:
            pc.create_index(
                name=index_name,
                dimension=4096,
                metric='cosine',
                spec=ServerlessSpec(
                    cloud='aws',
                    region='us-east-1'
                )
            )
            print(f"인덱스 '{index_name}' 생성 완료")
        else:
            print(f"인덱스 '{index_name}'는 이미 존재합니다")
        
        return pc.Index(index_name)
    except Exception as e:
        print(f"Pinecone 인덱스 생성 오류: {e}")
        return None


def split_markdown_document(markdown_text):
    """
    Technical writing 문서 split
    1. MarkdownHeaderTextSplitter로 H1, H2 기준 분리
    2. RecursiveCharacterTextSplitter로 size 300, overlap 50으로 분리
    """
    # H1, H2 기준으로 분리
    headers_to_split_on = [
        ("#", "title"),
        ("##", "section"),
    ]
    
    markdown_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=headers_to_split_on,
        strip_headers=False
    )
    
    md_header_splits = markdown_splitter.split_text(markdown_text)
    
    # 추가 분할 (size 300, overlap 50)
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50
    )
    
    splits = text_splitter.split_documents(md_header_splits)
    
    return splits


def create_embeddings(documents, doc_metadata):
    """
    임베딩 모델(Upstage)을 사용하여 임베딩 생성 및 메타데이터 구성
    
    메타데이터:
    - H1=title
    - H2=section
    - content=content
    - category=doc_type
    - source_type=notion
    - source_url=notion_url
    - source_updated_at=notion_last_edited_time
    - created_at=current_utc_time
    """
    embeddings_model = UpstageEmbeddings(
        api_key=UPSTAGE_API_KEY,
        model="solar-embedding-1-large"
    )
    
    vectors = []
    
    for idx, doc in enumerate(documents):
        # 텍스트 임베딩
        text = doc.page_content
        embedding = embeddings_model.embed_query(text)
        
        # 메타데이터 구성
        metadata = {
            'title': doc.metadata.get('title', ''),
            'section': doc.metadata.get('section', ''),
            'content': text,
            'category': doc_metadata.get('doc_type', 'technical_writing'),
            'source_type': 'notion',
            'source_url': doc_metadata.get('notion_url', ''),
            'source_updated_at': doc_metadata.get('notion_last_edited_time', ''),
            'created_at': datetime.now(timezone.utc).isoformat()
        }
        
        # Pinecone 벡터 형식
        vector_id = f"{doc_metadata.get('doc_type', 'doc')}_{idx}"
        vectors.append({
            'id': vector_id,
            'values': embedding,
            'metadata': metadata
        })
    
    return vectors


def save_to_pinecone(index, vectors, batch_size=100):
    """Pinecone index에 임베딩 저장"""
    try:
        # 배치로 업로드
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            index.upsert(vectors=batch)
            print(f"배치 {i//batch_size + 1} 업로드 완료 ({len(batch)}개 벡터)")
        
        print(f"총 {len(vectors)}개 벡터 저장 완료")
        return True
    except Exception as e:
        print(f"Pinecone 저장 오류: {e}")
        return False


def process_document(team_id, markdown_text, doc_metadata):
    """
    전체 프로세스 실행
    
    Args:
        team_id: 팀 ID
        markdown_text: 마크다운 문서 텍스트
        doc_metadata: 문서 메타데이터
            - doc_type: 문서 타입
            - notion_url: Notion URL
            - notion_last_edited_time: Notion 마지막 수정 시간
    """
    print(f"\n=== 팀 {team_id} 문서 처리 시작 ===")
    
    # 1. Pinecone 인덱스 생성/가져오기
    index = create_pinecone_index(team_id)
    if not index:
        return False
    
    # 2. 문서 분할
    print("문서 분할 중...")
    documents = split_markdown_document(markdown_text)
    print(f"총 {len(documents)}개 청크로 분할 완료")
    
    # 3. 임베딩 생성
    print("임베딩 생성 중...")
    vectors = create_embeddings(documents, doc_metadata)
    print(f"총 {len(vectors)}개 벡터 생성 완료")
    
    # 4. Pinecone에 저장
    print("Pinecone에 저장 중...")
    success = save_to_pinecone(index, vectors)
    
    if success:
        print(f"=== 팀 {team_id} 문서 처리 완료 ===\n")
    
    return success


def main():
    """메인 실행 함수"""
    # 1. DB에서 team_id 가져오기
    print("DB에서 team_id 가져오는 중...")
    team_ids = get_team_ids_from_db()
    print(f"총 {len(team_ids)}개 팀 발견: {team_ids}")
    
    # DB 연결 실패 시 테스트용 team_id 사용
    if not team_ids:
        print("\n DB 연결 실패. 테스트 모드로 실행합니다.")
        team_ids = ['testteam-001']  # 테스트용 team_id
    
    # 예시: 특정 팀의 문서 처리
    if team_ids:
        example_team_id = team_ids[0]
        
        # 예시 마크다운 문서
        example_markdown = """
# 프로젝트 개요
이것은 프로젝트 개요입니다.

## 기술 스택
프론트엔드: React, TypeScript
백엔드: FastAPI, Python

## 아키텍처
시스템 아키텍처 설명...
"""
        
        # 예시 메타데이터
        example_metadata = {
            'doc_type': 'technical_writing',
            'notion_url': 'https://notion.so/example',
            'notion_last_edited_time': '2025-11-10T00:00:00Z'
        }
        
        # 문서 처리
        process_document(example_team_id, example_markdown, example_metadata)


if __name__ == "__main__":
    main()
