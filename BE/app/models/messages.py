from sqlalchemy import Column, Integer, Text, DateTime, ForeignKey, func, String
from app.db.base_class import Base

class Message(Base):
    __tablename__ = "message"

    _id = Column(Integer, primary_key=True, autoincrement=True)
    chat_room_id = Column(Integer, ForeignKey("chat_room._id"), nullable=False, index=True)
    role = Column(String(16), nullable=False, index=True) 
    user_id = Column(Integer, nullable=True, index=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
 