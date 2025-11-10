from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.models.users import User
from app.models.enums import DocumentStatus, DocumentCategory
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
    docs = await crud_documents.list_documents(
        db=db,
        team_id=team_id,
        user=current_user,
        category=category,
        status=status,
        day_before=day_before
    )
    return {"data": docs}

@router.get("/stat-category", response_model=SuccessResponse[List[CategoryCount]], tags=TAGS)
async def stat_category(
    team_id: int,
    current_user: User = Depends(get_current_user), 
    db: AsyncSession = Depends(get_db_session)
):
    stats = await crud_documents.stat_category_counts(
        db=db, 
        team_id=team_id,
        user=current_user
    )
    return {"data": stats}

@router.get("/recent", response_model=SuccessResponse[List[DocumentRead]], tags=TAGS)
async def list_recent_documents(
    team_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    limit: int = 10 
):
    docs = await crud_documents.list_recently_viewed_documents(
        db=db,
        user=current_user,
        team_id=team_id,
        limit=limit
    )
    return {"data": docs}