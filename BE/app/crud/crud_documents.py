from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func
from fastapi import HTTPException, status 
from datetime import datetime

from app.models.enums import DocumentStatus, DocumentCategory 
from app.models.documents import Document
from app.models.users import User  
from app.schemas.documents import DocumentUpdate

async def get_document_with_auth(
    db: AsyncSession, 
    document_id: int, 
    user: User 
) -> Document:
    doc = await db.get(Document, document_id)
    
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="문서를 찾을 수 없습니다."
        )
        
    user_team_ids = [team.id for team in user.teams]
    if doc.team_id not in user_team_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="이 문서에 접근할 권한이 없습니다."
        )
        
    return doc


async def update_document(
    db: AsyncSession, 
    document_id: int, 
    user: User,             
    data: DocumentUpdate 
) -> Optional[Document]:
    db_doc = await get_document_with_auth(
        db=db, 
        document_id=document_id, 
        user=user
    )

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
    team_id: Optional[int] = None,
    category: Optional[DocumentCategory] = None,
    status: Optional[DocumentStatus] = None,
    updated_since: Optional[datetime] = None
) -> List[Document]:
    
    stmt = select(Document).where(Document.team_id == team_id)
    
    if category:
        stmt = stmt.where(Document.category == category)
        
    stmt = stmt.order_by(Document.created_at.desc())
    res = await db.execute(stmt)
    return res.scalars().all()


async def stat_category_counts(
    db: AsyncSession, 
    team_id: int
) -> List[dict]:
    
    stmt = select(Document.category, func.count(Document.id))\
        .where(Document.team_id == team_id)\
        .group_by(Document.category)

    res = await db.execute(stmt)
    return [{"category": row[0], "count": int(row[1] or 0)} for row in res.all()]
