# app/models/mattermost.py

from app.db.base import Base
from sqlalchemy import Column, Integer, String, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship


class MattermostRegistration(Base):
  """
  Dokko 사용자와 Mattermost 채널 ID를 매핑하는 모델.
  슬래시(/register) 명령어로 이 테이블의 데이터가 생성됩니다.
  """
  __tablename__ = "mattermost_registrations"

  id = Column(Integer, primary_key=True, index=True)

  # Mattermost에서 받은 정보
  channel_id = Column(String(26), index=True, nullable=False)
  mm_team_id = Column(String(26), nullable=False)

  # 사용자가 지정한 별칭 (예: "회의 채널")
  alias = Column(String(100), nullable=False)

  # Dokko 사용자 ID (FK)
  team_id = Column(Integer, ForeignKey("team.id"), unique=True, nullable=False)

  # User 모델과의 관계 (N:1)
  team = relationship("Team")
