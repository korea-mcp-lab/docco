from sqlalchemy import Column, String, Integer, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.db.base_class import Base
import enum

class TokenSource(enum.Enum):
    NOTION = "notion"
    MATTERMOST = "mattermost"
    GITHUB = "github"
    DISCORD = "discord"

class Token(Base):
    __tablename__ = "token"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teamId = Column(Integer, ForeignKey("team.id"), nullable=False)
    source = Column(Enum(TokenSource), nullable=False)
    api_token = Column(String(255), nullable=True)

    team = relationship("Team", back_populates="tokens")