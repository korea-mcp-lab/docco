from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List
from app.models.enums import DocumentCategory

class DocumentRead(BaseModel):
    id: int
    title: str
    content: Optional[str] = None
    source_url: Optional[str] = None
    source_type: Optional[str] = None
    category: Optional[str] = None
    status: str
    team_id: Optional[int] = None
    source_updated_at: Optional[datetime] = None  # 외부 소스에서의 마지막 업데이트 시간
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class DocumentUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    category: Optional[DocumentCategory] = None
    source_updated_at: Optional[datetime] = None  # 외부 소스에서의 마지막 업데이트 시간

    class Config:
        json_schema_extra = {
            "example": {
                "title": "RAG 시스템 아키텍처 v1.2",
                "content": "Vector DB를 ChromaDB에서 Meilisearch로 변경하는 내용 반영.",
                "category": "meeting",
            }
        }

class CategoryCount(BaseModel):
    category: Optional[str]
    count: int


class EmbeddingSyncRequest(BaseModel):
    document_ids: Optional[List[int]] = None
