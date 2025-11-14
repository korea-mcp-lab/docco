"""
Notion 동기화 관련 CRUD 작업
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime
from typing import Optional

from app.models.documents import Document
from app.models.enums import DocumentStatus, DocumentCategory


async def save_notion_document(
    db: AsyncSession,
    page_id: str,
    title: str,
    content: str,
    doc_type: str,
    url: str,
    last_edited_time: str,
    team_id: Optional[int] = None
) -> Optional[Document]:
    """
    Notion 페이지 데이터를 MySQL에 저장 (중복 체크 포함)
    
    Args:
        db: 데이터베이스 세션
        page_id: Notion 페이지 ID
        title: 문서 제목
        content: 문서 내용 (Technical Writing 적용된)
        doc_type: 문서 타입 (회의록, 회고록, 기술문서, 가이드)
        url: Notion 페이지 URL
        last_edited_time: Notion에서의 마지막 수정 시간
        team_id: 팀 ID (옵션)
    
    Returns:
        저장된 또는 업데이트된 Document 객체 또는 None
    """
    try:
        # 문서 타입을 DocumentCategory enum으로 매핑
        category_map = {
            "회의록": DocumentCategory.MEETING,
            "회고록": DocumentCategory.RETROSPECTIVE,
            "기술문서": DocumentCategory.TECHNICAL,
            "가이드": DocumentCategory.GUIDE
        }
        category = category_map.get(doc_type, None)
        
        # Notion last_edited_time을 datetime으로 변환
        source_updated_at = None
        if last_edited_time:
            try:
                # ISO 8601 형식: "2025-01-15T10:30:00.000Z"
                source_updated_at = datetime.fromisoformat(last_edited_time.replace('Z', '+00:00'))
            except Exception as e:
                print(f"  ⚠️ 날짜 파싱 실패: {e}")
        
        # 중복 체크: source_url로 기존 문서 확인
        existing_doc = await get_document_by_source_url(db, url)
        
        if existing_doc:
            # 기존 문서 업데이트
            print(f"  🔄 기존 문서 업데이트: {title[:40]} (ID: {existing_doc.id})")
            updated_doc = await update_notion_document(
                db=db,
                document=existing_doc,
                content=content,
                doc_type=doc_type,
                last_edited_time=last_edited_time
            )
            return updated_doc
        else:
            # 새 문서 생성
            document = Document(
                title=title,
                content=content,
                source_url=url,
                source_type="notion",
                category=category,
                status=DocumentStatus.PUBLISHED,
                team_id=team_id,
                source_updated_at=source_updated_at
            )
            
            db.add(document)
            await db.commit()
            await db.refresh(document)
            
            return document
        
    except Exception as e:
        await db.rollback()
        print(f"  ❌ 문서 저장 실패: {title[:40]} - {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


async def get_document_by_source_url(
    db: AsyncSession,
    source_url: str
) -> Optional[Document]:
    """
    source_url로 문서 조회 (중복 체크용)
    
    Args:
        db: 데이터베이스 세션
        source_url: Notion 페이지 URL
    
    Returns:
        Document 객체 또는 None
    """
    stmt = select(Document).where(Document.source_url == source_url)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def update_notion_document(
    db: AsyncSession,
    document: Document,
    content: str,
    doc_type: str,
    last_edited_time: str
) -> Optional[Document]:
    """
    기존 Notion 문서 업데이트
    
    Args:
        db: 데이터베이스 세션
        document: 기존 Document 객체
        content: 새로운 문서 내용
        doc_type: 문서 타입
        last_edited_time: 마지막 수정 시간
    
    Returns:
        업데이트된 Document 객체 또는 None
    """
    try:
        # 문서 타입을 DocumentCategory enum으로 매핑
        category_map = {
            "회의록": DocumentCategory.MEETING,
            "회고록": DocumentCategory.RETROSPECTIVE,
            "기술문서": DocumentCategory.TECHNICAL,
            "가이드": DocumentCategory.GUIDE
        }
        category = category_map.get(doc_type, None)
        
        # Notion last_edited_time을 datetime으로 변환
        source_updated_at = None
        if last_edited_time:
            try:
                source_updated_at = datetime.fromisoformat(last_edited_time.replace('Z', '+00:00'))
            except Exception:
                pass
        
        # 문서 업데이트
        document.content = content
        document.category = category
        document.source_updated_at = source_updated_at
        
        await db.commit()
        await db.refresh(document)
        
        return document
        
    except Exception:
        await db.rollback()
        return None


