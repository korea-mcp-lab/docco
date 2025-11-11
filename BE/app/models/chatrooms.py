from sqlalchemy import Column, Integer, String, DateTime, func
from app.db.base_class import Base


class ChatRoom(Base):
    __tablename__ = "chat_room"

    id = Column(Integer, primary_key=True, autoincrement=True)

    title = Column(String(255), nullable=True, default="New Chat")
    user_id = Column(Integer, nullable=False, index=True)
    team_id = Column(Integer, nullable=False, index=True)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now())
