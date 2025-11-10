from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.dialects import mysql
from sqlalchemy import func
from fastapi import HTTPException, status 
from datetime import datetime, timedelta, timezone

# from app.crud.crud_auth_team import verify_team_membership
from app.models.enums import DocumentStatus, DocumentCategory 
from app.models.documents import Document
from app.models.users import User  
from app.schemas.documents import DocumentUpdate
from app.models.user_document_view import UserDocumentView
from app.crud.crud_team import is_user_in_team

async def _record_document_view(
    db: AsyncSession, 
    document_id: int, 
    user_id: int
):
    try:
        insert_stmt = mysql.insert(UserDocumentView).values(
            user_id=user_id,
            document_id=document_id
        )
        
        on_duplicate_key_stmt = insert_stmt.on_duplicate_key_update(
            viewed_at=func.now()
        )
        
        await db.execute(on_duplicate_key_stmt)
        await db.commit()
    except Exception as e:
        await db.rollback()
        print(f"Failed to record document view: {e}")
        
async def get_document_with_auth(
    db: AsyncSession, 
    document_id: int, 
    user: User 
) -> Document:
    """
    ID로 문서를 조회하고, 사용자가 해당 문서에 접근 권한이 있는지 확인합니다.
    """
    doc = await db.get(Document, document_id)
    
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="문서를 찾을 수 없습니다.")

    if not doc.team_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="문서에 팀이 지정되지 않아 접근할 수 없습니다.")

    if not is_user_in_team(db=db, team_id=doc.team_id, user_id=user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="해당 팀의 멤버가 아니어서 문서에 접근할 수 없습니다.")
    
    await db.refresh(doc)
    
    await _record_document_view(db, document_id, user.id)
    
    return doc


async def update_document(
    db: AsyncSession, 
    document_id: int, 
    user: User,             
    data: DocumentUpdate 
) -> Optional[Document]:
    """
    문서 내용을 수정합니다. 완료 시 상태를 COMPLETED로 변경합니다.
    """
    db_doc = await get_document_with_auth(db=db, document_id=document_id, user=user)

    update_data = data.model_dump(exclude_unset=True)
    
    for k, v in update_data.items():
        if hasattr(db_doc, k):
            setattr(db_doc, k, v)
    
    db_doc.status = DocumentStatus.COMPLETED

    db.add(db_doc)
    await db.commit()
    await db.refresh(db_doc)
    return db_doc

async def list_documents(
    db: AsyncSession,
    team_id: int,
    user: User,
    category: Optional[DocumentCategory] = None,
    status: Optional[DocumentStatus] = None,
    day_before: Optional[int] = None
) -> List[Document]:

    stmt = select(Document).where(Document.team_id == team_id)
    
    if not is_user_in_team(db=db, team_id=team_id, user_id=user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="해당 팀의 멤버가 아니어서 문서에 접근할 수 없습니다.")
    
    if category:
        stmt = stmt.where(Document.category == category)
    if status:
        stmt = stmt.where(Document.status == status)
        
    days_to_subtract = day_before if day_before is not None else 7
    query_date = datetime.now(timezone.utc) - timedelta(days=days_to_subtract)
    stmt = stmt.where(Document.updated_at >= query_date)
    stmt = stmt.order_by(Document.updated_at.desc())
    
    res = await db.execute(stmt)
    return res.scalars().all()


async def stat_category_counts(
    db: AsyncSession, 
    team_id: int,
    user: User
) -> List[dict]:
    """
    팀의 문서 카테고리별 개수를 통계냅니다.
    """
    if not is_user_in_team(db=db, team_id=team_id, user_id=user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="해당 팀의 멤버가 아니어서 문서에 접근할 수 없습니다.")

    stmt = select(Document.category, func.count(Document.id))\
        .where(Document.team_id == team_id)\
        .group_by(Document.category)

    res = await db.execute(stmt)
    return [{"category": row[0], "count": int(row[1] or 0)} for row in res.all()]

async def list_recently_viewed_documents(
    db: AsyncSession, 
    user: User, 
    team_id: int,
    limit: int = 10
) -> List[Document]:
    
    if not is_user_in_team(db=db, team_id=team_id, user_id=user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="해당 팀의 멤버가 아니어서 문서에 접근할 수 없습니다.")

    """
    사용자가 최근 열람한 문서 목록을 조회합니다.
    """
    stmt = select(Document).join(
        UserDocumentView,
        UserDocumentView.document_id == Document.id
    ).where(
        UserDocumentView.user_id == user.id,
        Document.team_id == team_id
    ).order_by(
        UserDocumentView.viewed_at.desc()
    ).limit(limit)
    
    res = await db.execute(stmt)
    return res.scalars().unique().all()

