from sqlalchemy import Column, String, Boolean, Integer
from sqlalchemy.orm import relationship
from app.db.base_class import Base
from app.models.user_team import user_team_association

class User(Base):
    __tablename__ = "user"
    
    _id = Column(Integer, primary_key=True, autoincrement=True)
    userId = Column(String(255), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    edu = Column(String(255), nullable=False)
    entRegn = Column(String(255), nullable=False)
    clss = Column(String(255), nullable=False)
    
    teams = relationship("Team", secondary=user_team_association, back_populates="users", lazy="selectin")