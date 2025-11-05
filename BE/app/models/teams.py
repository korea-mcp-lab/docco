from sqlalchemy import Column, String, Integer, Text, DateTime, func
from sqlalchemy.orm import relationship
from app.db.base_class import Base
from app.models.user_team import user_team_association

class Team(Base):
    __tablename__ = "team"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teamCode = Column(String(255), nullable=False, unique=True)
    projectName = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    inviteCode = Column(String(255), nullable=False, unique=True)  # 초대 코드
    created_at = Column(DateTime, server_default=func.now())

    users = relationship("User", secondary=user_team_association, back_populates="teams", lazy="selectin")
    tokens = relationship("Token", back_populates="team", lazy="selectin")