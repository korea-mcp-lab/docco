from sqlalchemy import Column, Integer, String, DateTime, Text, func, ForeignKey, Enum
from app.db.base_class import Base
from app.models.enums import DocumentStatus, DocumentCategory

class Document(Base):
    __tablename__ = "document"

    id = Column(Integer, primary_key=True, autoincrement=True)

    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=True)
    source_url = Column(String(1000), nullable=True)
    source_type = Column(String(100), nullable=True)
    category = Column(Enum(DocumentCategory), nullable=True, index=True)
    status = Column(Enum(DocumentStatus), nullable=False, default=DocumentStatus.DRAFT, index=True)
    team_id = Column(Integer, ForeignKey("team.id", ondelete="SET NULL"), nullable=True, index=True)
    source_updated_at = Column(DateTime, nullable=True, comment="외부 소스(Notion, GitHub 등)에서 문서가 마지막으로 업데이트된 시간")

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())