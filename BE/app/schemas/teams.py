from pydantic import BaseModel
from datetime import datetime


class TeamBase(BaseModel):
    teamCode: str
    projectName: str
    description: str | None = None


class TeamCreate(TeamBase):
    """팀 생성 요청 스키마"""
    pass


class TeamRead(TeamBase):
    """팀 조회 응답 스키마"""
    id: int
    inviteCode: str
    created_at: datetime | None = None

    class Config:
        from_attributes = True


class TeamInviteUrl(BaseModel):
    """팀 초대 URL 스키마"""
    inviteUrl: str


class TokenResponseBase(BaseModel):
    """토큰 응답 기본 스키마"""
    has_token: bool
    api_token: str | None = None


class NotionTokenResponse(TokenResponseBase):
    """노션 토큰 조회 응답 스키마"""
    pass


class GitHubTokenResponse(TokenResponseBase):
    """GitHub 토큰 조회 응답 스키마"""
    pass


class MattermostTokenResponse(TokenResponseBase):
    """Mattermost 토큰 조회 응답 스키마"""
    pass