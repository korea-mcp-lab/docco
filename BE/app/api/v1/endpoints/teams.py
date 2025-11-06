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
    NotionTokenResponse,
    GitHubTokenResponse,
    MattermostTokenResponse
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
    """내가 속한 팀 목록 조회"""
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


@router.post(
    "/{team_id}/notion",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=TAGS
)
async def save_notion_token(
    team_id: int,
    api_token: str = Body(..., embed=True, description="Notion API 토큰"),
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """노션 토큰 저장 (기존 토큰이 있으면 업데이트)"""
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
            detail="해당 팀의 노션 토큰을 저장할 권한이 없습니다."
        )

    # 노션 토큰 저장 또는 업데이트
    existing_token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.NOTION
    )
    
    token = await crud_token.create_or_update_token(
        db, team_id, TokenSource.NOTION, api_token
    )
    
    message = "노션 토큰이 업데이트되었습니다." if existing_token else "노션 토큰이 저장되었습니다."
    return {"data": {"message": message, "team_id": team_id}}


@router.get(
    "/{team_id}/notion",
    response_model=SuccessResponse[NotionTokenResponse],
    tags=TAGS
)
async def get_notion_token(
    team_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """노션 토큰 조회"""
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
            detail="해당 팀의 노션 토큰을 조회할 권한이 없습니다."
        )

    # 노션 토큰 조회
    token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.NOTION
    )
    
    if token:
        return {"data": NotionTokenResponse(has_token=True, api_token=token.api_token)}
    else:
        return {"data": NotionTokenResponse(has_token=False)}


@router.post(
    "/{team_id}/github",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=TAGS
)
async def save_github_token(
    team_id: int,
    api_token: str = Body(..., embed=True, description="GitHub API 토큰"),
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """GitHub 토큰 저장 (기존 토큰이 있으면 업데이트)"""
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
            detail="해당 팀의 GitHub 토큰을 저장할 권한이 없습니다."
        )

    # GitHub 토큰 저장 또는 업데이트
    existing_token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.GITHUB
    )
    
    token = await crud_token.create_or_update_token(
        db, team_id, TokenSource.GITHUB, api_token
    )
    
    message = "GitHub 토큰이 업데이트되었습니다." if existing_token else "GitHub 토큰이 저장되었습니다."
    return {"data": {"message": message, "team_id": team_id}}


@router.get(
    "/{team_id}/github",
    response_model=SuccessResponse[GitHubTokenResponse],
    tags=TAGS
)
async def get_github_token(
    team_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """GitHub 토큰 조회"""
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
            detail="해당 팀의 GitHub 토큰을 조회할 권한이 없습니다."
        )

    # GitHub 토큰 조회
    token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.GITHUB
    )
    
    if token:
        return {"data": GitHubTokenResponse(has_token=True, api_token=token.api_token)}
    else:
        return {"data": GitHubTokenResponse(has_token=False)}


@router.post(
    "/{team_id}/mattermost",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=TAGS
)
async def save_mattermost_token(
    team_id: int,
    api_token: str = Body(..., embed=True, description="Mattermost API 토큰"),
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """Mattermost 토큰 저장 (기존 토큰이 있으면 업데이트)"""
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
            detail="해당 팀의 Mattermost 토큰을 저장할 권한이 없습니다."
        )

    # Mattermost 토큰 저장 또는 업데이트
    existing_token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.MATTERMOST
    )
    
    token = await crud_token.create_or_update_token(
        db, team_id, TokenSource.MATTERMOST, api_token
    )
    
    message = "Mattermost 토큰이 업데이트되었습니다." if existing_token else "Mattermost 토큰이 저장되었습니다."
    return {"data": {"message": message, "team_id": team_id}}


@router.get(
    "/{team_id}/mattermost",
    response_model=SuccessResponse[MattermostTokenResponse],
    tags=TAGS
)
async def get_mattermost_token(
    team_id: int,
    current_user = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
    """Mattermost 토큰 조회"""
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
            detail="해당 팀의 Mattermost 토큰을 조회할 권한이 없습니다."
        )

    # Mattermost 토큰 조회
    token = await crud_token.get_token_by_team_and_source(
        db, team_id, TokenSource.MATTERMOST
    )
    
    if token:
        return {"data": MattermostTokenResponse(has_token=True, api_token=token.api_token)}
    else:
        return {"data": MattermostTokenResponse(has_token=False)}