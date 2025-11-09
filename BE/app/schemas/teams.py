from pydantic import BaseModel
from datetime import datetime
from typing import List


class TeamMember(BaseModel):
    """팀원 정보 스키마"""
    id: int
    name: str
    email: str

    class Config:
        from_attributes = True


class TeamBase(BaseModel):
    teamCode: str
    projectName: str
    description: str | None = None


class TeamCreate(TeamBase):
    """팀 생성 요청 스키마"""
    pass


class TeamUpdate(BaseModel):
    """팀 수정 요청 스키마"""
    teamCode: str | None = None
    projectName: str | None = None
    description: str | None = None


class TeamRead(TeamBase):
    """팀 조회 응답 스키마"""
    id: int
    inviteCode: str
    member_count: int
    members: List[TeamMember] = []
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class TeamInviteUrl(BaseModel):
    """팀 초대 URL 스키마"""
    inviteUrl: str


class TokenResponse(BaseModel):
    """토큰 응답 스키마"""
    has_token: bool
    api_token: str | None = None