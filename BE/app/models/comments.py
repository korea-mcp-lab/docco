from sqlalchemy import Column, ForeignKey,Integer, String
from app.db.base_class import Base

class Comment(Base):
    id = Column(Integer,primary_key=True)
    description = Column(String(255),nullable=True)
    post_id = Column(Integer, ForeignKey("post.id"))