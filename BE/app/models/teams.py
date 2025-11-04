from sqlalchemy import Column, String, Integer
from sqlalchemy.orm import relationship
from app.db.base_class import Base
from app.models.user_team import user_team_association

class Team(Base):
    __tablename__ = "team"
    
    _id = Column(Integer, primary_key=True, autoincrement=True)
    teamCode = Column(String(255), nullable=False, unique=True)
    projectName = Column(String(255), nullable=False)
    inviteCode = Column(String(255), nullable=False, unique=True)  # 초대 코드
    
    users = relationship("User", secondary=user_team_association, back_populates="teams", lazy="select")
    tokens = relationship("Token", back_populates="team", lazy="select")