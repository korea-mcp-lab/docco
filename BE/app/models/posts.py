from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from app.db.base_class import Base

class Post(Base):
    id = Column(Integer,primary_key = True)
    title = Column(String(255),nullable= False)
    description = Column(String(255),nullable= False)
    comments = relationship("Comment", back_populates="post")