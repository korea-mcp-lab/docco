from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from typing import Optional
from app.models.users import User
from datetime import datetime, timedelta, timezone
from app.models.enums import DocumentStatus, DocumentCategory
from app.models.documents import Document

from app.db.session import get_db_session
from app.crud import crud_documents
from app.schemas.documents import (
    DocumentRead,
    DocumentUpdate,
    CategoryCount,
)
from app.schemas.response import SuccessResponse
from app.core.auth import get_current_user

router = APIRouter()
TAGS = ["Docs"]

def check_team_auth(team_id: int, user: User):
    """사용자가 해당 팀에 속해있는지 확인합니다."""
    user_team_ids = [team.id for team in user.teams]
    if team_id not in user_team_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="해당 팀에 접근할 권한이 없습니다."
        )
    
# 문서 상세 조회
@router.get("/{document_id}/detail", response_model=SuccessResponse[DocumentRead], tags=TAGS)
async def get_document_detail(
    document_id: int,
    current_user: User =Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    doc = await crud_documents.get_document_with_auth(
        db=db, 
        document_id=document_id, 
        user=current_user
    )    
    return {"data": doc}

# 문서 수정
@router.patch("/{document_id}", response_model=SuccessResponse[DocumentRead], tags=TAGS)
async def patch_document(
    document_id: int,
    payload: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    doc = await crud_documents.update_document(
        db=db, 
        document_id=document_id, 
        user=current_user,
        data=payload 
    )    

    return {"data": doc}

# 문서 리스트 조회
@router.get("/", response_model=SuccessResponse[List[DocumentRead]], tags=TAGS)
async def list_documents(
    team_id: int,
    current_user: User = Depends(get_current_user),
    category: Optional[DocumentCategory] = None,
    status: Optional[DocumentStatus] = None,
    day_before: Optional[int] = None,
    db: AsyncSession = Depends(get_db_session)
):
    check_team_auth(team_id, current_user)
    stmt = select(Document).where(Document.team_id == team_id)
    if category:
        stmt = stmt.where(Document.category == category)
    if status:
        stmt = stmt.where(Document.status == status)
        
    days_to_subtract = day_before if day_before is not None else 7
    now_aware_utc = datetime.now(timezone.utc)
    now_naive_utc = now_aware_utc.replace(tzinfo=None)
    query_date = now_naive_utc - timedelta(days=days_to_subtract)
        
    stmt = stmt.where(Document.updated_at >= query_date)
    stmt = stmt.order_by(Document.updated_at.desc())
    
    docs = await db.execute(stmt)
    return {"data": docs.scalars().all()}

@router.get("/stat-category", response_model=SuccessResponse[List[CategoryCount]], tags=TAGS)
async def stat_category(
    team_id: int,
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db_session)
):
    check_team_auth(team_id, current_user)

    stats = await crud_documents.stat_category_counts(
        db=db, 
        team_id=team_id
    )
    return {"data": stats}

