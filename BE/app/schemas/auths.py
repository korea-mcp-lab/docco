from pydantic import BaseModel
from typing import Optional, List


class UserBase(BaseModel):
    """사용자 기본 스키마"""
    name: str
    email: str


class UserInfo(UserBase):
    """SSO userinfo 응답 스키마"""
    userId: str


class TeamData(BaseModel):
    """SSO teams 배열의 각 항목 스키마"""
    category: Optional[str] = None
    teamCode: Optional[str] = None
    subject: Optional[str] = None
    projectName: Optional[str] = None
    role: Optional[str] = None


class SSOUser(UserBase):
    """SSO Open API 사용자 정보 스키마"""
    name: Optional[str] = ""  # UserBase의 name을 오버라이드 (Optional)
    edu: Optional[str] = ""
    entRegn: Optional[str] = ""
    retireYn: Optional[str] = ""
    clss: Optional[str] = ""
    teams: List[TeamData] = []


class SSOAuthResponse(BaseModel):
    """SSO 인증 응답 스키마"""
    userinfo: UserInfo
    sso_user: SSOUser


class UserResponse(UserBase):
    """User 응답 스키마"""
    userId: str


class UserRead(UserBase):
    """사용자 정보 조회 응답 스키마"""
    pass


class LogoutResponse(BaseModel):
    """로그아웃 응답 스키마"""
    message: str


class CallbackResponse(BaseModel):
    """로그인 콜백 응답 스키마"""
    message: str
    user: UserResponse
    created_teams_count: int
    userinfo: dict
    sso_user: dict

