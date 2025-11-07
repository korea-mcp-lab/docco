from fastapi import APIRouter, Depends, HTTPException, Request, status, Body
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.db.session import get_db_session
from app.crud import crud_team, crud_token
from app.core.auth import get_current_user
from app.schemas.teams import (
    TeamCreate, 
    TeamRead, 
    TeamInviteUrl, 
    TokenResponse
)
from app.schemas.response import SuccessResponse
from app.models.tokens import TokenSource

router = APIRouter()
TAGS = ["Teams"]


@router.get(
    "/",
    response_model=SuccessResponse[List[TeamRead]],
    tags=TAGS
)
async def get_my_teams(
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """현재 로그인한 사용자의 **팀 목록**을 조회합니다.

    사용자는 JWT 토큰을 통해 인증되며,

    본인이 속한 팀(`user_id` 기반)들의 정보를 반환합니다."""
    user_id = current_user.id
    teams = await crud_team.get_teams_by_user(db=db, user_id=user_id)
    return {"data": teams}


@router.post(
    "/",
    response_model=SuccessResponse[TeamRead],
    status_code=status.HTTP_201_CREATED,
    tags=TAGS
)
async def create_team(
    team_in: TeamCreate,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """팀 생성"""
    # teamCode 중복 체크
    existing_team = await crud_team.get_team_by_team_code(db, team_in.teamCode)
    if existing_team:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미 존재하는 팀 코드입니다."
        )

    # 팀 생성
    db_team = await crud_team.create_team(db=db, team_in=team_in)

    # 생성한 사람을 팀에 추가
    user_id = current_user.id
    await crud_team.add_user_to_team(db, user_id, db_team.id)

    return {"data": db_team}


@router.get(
    "/join/{invite_code}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def get_team_by_invite_code(
    invite_code: str,
    db: AsyncSession = Depends(get_db_session)
):
    """초대 코드로 팀 정보 조회"""
    # 초대 코드로 팀 조회
    db_team = await crud_team.get_team_by_invite_code(db, invite_code)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="유효하지 않은 초대 코드입니다."
        )

    return {"data": db_team}


@router.post(
    "/join/{invite_code}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def join_team(
    invite_code: str,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """초대 코드로 팀 가입"""
    # 초대 코드로 팀 조회
    db_team = await crud_team.get_team_by_invite_code(db, invite_code)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="유효하지 않은 초대 코드입니다."
        )

    # 이미 팀에 속해있는지 확인
    user_id = current_user.id
    is_member = await crud_team.is_user_in_team(db, user_id, db_team.id)       
    if is_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미 해당 팀에 속해 있습니다."
        )

    # 팀에 추가
    await crud_team.add_user_to_team(db, user_id, db_team.id)

    return {"data": db_team}


@router.get(
    "/{team_id}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def get_team(
    team_id: int,
    db: AsyncSession = Depends(get_db_session)
):
    """팀 정보 조회"""
    db_team = await crud_team.get_team_by_id(db, team_id)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="팀을 찾을 수 없습니다."
        )
    return {"data": db_team}


@router.post(
    "/{team_id}/invite-url",
    response_model=SuccessResponse[TeamInviteUrl],
    tags=TAGS
)
async def create_team_invite_url(
    team_id: int,
    request: Request,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """팀 초대 URL 생성"""
    # 팀 조회
    db_team = await crud_team.get_team_by_id(db, team_id)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="팀을 찾을 수 없습니다."
        )

    # 사용자가 해당 팀에 속해있는지 확인
    user_id = current_user.id
    is_member = await crud_team.is_user_in_team(db, user_id, team_id)
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="해당 팀의 초대 URL을 생성할 권한이 없습니다."
        )

    # 새로운 invite code 생성
    new_invite_code = await crud_team.regenerate_invite_code(db, db_team)

    # 초대 URL 생성
    base_url = f"{request.url.scheme}://{request.url.netloc}"
    invite_url = f"{base_url}/api/v1/teams/join/{new_invite_code}"

    return {"data": TeamInviteUrl(inviteUrl=invite_url)}


SOURCE_NAMES = {
    TokenSource.NOTION: "노션",
    TokenSource.GITHUB: "GitHub",
    TokenSource.MATTERMOST: "Mattermost"
}


@router.post(
    "/{team_id}/tokens/{source}",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=TAGS
)
async def save_token(
    team_id: int,
    source: TokenSource,
    api_token: str = Body(..., embed=True, description="API 토큰"),
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """API 토큰 저장 (기존 토큰이 있으면 업데이트)
    
    - **source**: notion, github, mattermost 중 하나
    """
    # 팀 조회
    db_team = await crud_team.get_team_by_id(db, team_id)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="팀을 찾을 수 없습니다."
        )

    # 사용자가 해당 팀에 속해있는지 확인
    user_id = current_user.id
    is_member = await crud_team.is_user_in_team(db, user_id, team_id)
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"해당 팀의 {SOURCE_NAMES[source]} 토큰을 저장할 권한이 없습니다."
        )

    # 토큰 저장 또는 업데이트
    existing_token = await crud_token.get_token_by_team_and_source(
        db, team_id, source
    )
    
    token = await crud_token.create_or_update_token(
        db, team_id, source, api_token
    )
    
    message = f"{SOURCE_NAMES[source]} 토큰이 {'업데이트' if existing_token else '저장'}되었습니다."
    return {"data": {"message": message, "team_id": team_id}}


@router.get(
    "/{team_id}/tokens/{source}",
    response_model=SuccessResponse[TokenResponse],
    tags=TAGS
)
async def get_token(
    team_id: int,
    source: TokenSource,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """API 토큰 조회
    
    - **source**: notion, github, mattermost 중 하나
    """
    # 팀 조회
    db_team = await crud_team.get_team_by_id(db, team_id)
    if not db_team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="팀을 찾을 수 없습니다."
        )

    # 사용자가 해당 팀에 속해있는지 확인
    user_id = current_user.id
    is_member = await crud_team.is_user_in_team(db, user_id, team_id)
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"해당 팀의 {SOURCE_NAMES[source]} 토큰을 조회할 권한이 없습니다."
        )

    # 토큰 조회
    token = await crud_token.get_token_by_team_and_source(
        db, team_id, source
    )
    
    if token:
        return {"data": TokenResponse(has_token=True, api_token=token.api_token)}
    else:
        return {"data": TokenResponse(has_token=False)}