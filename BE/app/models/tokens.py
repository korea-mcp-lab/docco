from sqlalchemy import Column, String, Integer, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.db.base_class import Base
import enum

class TokenSource(enum.Enum):
    DISCORD = "discord"
    NOTION = "notion"
    MATTERMOST = "mattermost"
    GITHUB = "github"
    JIRA = "jira"  # JIRA 추가
    SLACK = "slack"

class Token(Base):
    __tablename__ = "token"

    id = Column(Integer, primary_key=True, autoincrement=True)
    teamId = Column(Integer, ForeignKey("team.id"), nullable=False)
    source = Column(Enum(TokenSource), nullable=False)
    api_token = Column(String(1024), nullable=True)

    # JIRA 전용 컬럼
    project_name = Column(String(1024), nullable=True)

    channel_id = Column(String(1024), nullable=True)
    webhook_url = Column(String(1024), nullable=True)
    team = relationship("Team", back_populates="tokens")