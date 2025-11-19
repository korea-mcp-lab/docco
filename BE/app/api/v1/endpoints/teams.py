from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status, Body
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.crud import crud_team, crud_token
from app.db.session import get_db_session
from app.models.tokens import TokenSource
from app.schemas.response import SuccessResponse
from app.schemas.teams import (
  TeamCreate,
  TeamRead,
  TeamUpdate,
  TeamInviteUrl,
  TokenResponse,
  TeamMember
)
from app.utils.parsing import extract_github_repo_path

router = APIRouter()
TAGS = ["Teams"]

FRONTEND_URL_PROD = "https://k13a404.p.ssafy.io"


@router.get(
    "/",
    response_model=SuccessResponse[List[TeamRead]],
    tags=TAGS
)
async def get_my_teams(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """현재 로그인한 사용자의 **팀 목록**을 조회합니다.

  사용자는 JWT 토큰을 통해 인증되며,

  본인이 속한 팀(`user_id` 기반)들의 정보를 반환합니다."""
  user_id = current_user.id
  teams = await crud_team.get_teams_by_user(db=db, user_id=user_id)

  # 각 팀의 멤버 수 계산
  team_reads = []
  for team in teams:
    member_count = await crud_team.get_team_member_count(db, team.id)
    team_read = TeamRead(
        id=team.id,
        teamCode=team.teamCode,
        projectName=team.projectName,
        description=team.description,
        inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{team.inviteCode}",
        member_count=member_count,
        created_at=team.created_at
    )
    team_reads.append(team_read)

  return {"data": team_reads}


@router.post(
    "/",
    response_model=SuccessResponse[TeamRead],
    status_code=status.HTTP_201_CREATED,
    responses={
      status.HTTP_400_BAD_REQUEST: {
        "description": "이미 존재하는 팀 코드입니다."
      },
      status.HTTP_401_UNAUTHORIZED: {
        "description": "인증되지 않은 사용자입니다."
      },
      status.HTTP_500_INTERNAL_SERVER_ERROR: {
        "description": "서버 내부 오류"
      }
    },
    tags=TAGS
)
async def create_team(
    team_in: TeamCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  새로운 팀을 생성합니다.

  요청으로 전달된 `teamCode` 중복 여부를 확인한 뒤,

  팀을 등록하고 현재 로그인한 사용자를 해당 팀의 팀원으로 자동 추가합니다.
  """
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

  # 멤버 수 계산 (현재는 생성자 1명)
  member_count = await crud_team.get_team_member_count(db, db_team.id)
  team_read = TeamRead(
      id=db_team.id,
      teamCode=db_team.teamCode,
      projectName=db_team.projectName,
      description=db_team.description,
      inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{db_team.inviteCode}",
      member_count=member_count,
      created_at=db_team.created_at
  )

  return {"data": team_read}


@router.get(
    "/join/{invite_code}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def get_team_by_invite_code(
    invite_code: str,
    db: AsyncSession = Depends(get_db_session)
):
  """
  초대 코드(`inviteCode`)를 이용해 팀 정보를 조회합니다.

  해당 초대 코드가 존재하지 않으면 `404 Not Found` 오류를 반환합니다.

  이 API는 인증이 필요하지 않으며,

  초대 링크를 통해 접속 시 프런트엔드에서 팀 정보를 미리 보여주는 용도로 사용됩니다.
  """
  # 초대 코드로 팀 조회
  db_team = await crud_team.get_team_by_invite_code(db, invite_code)
  if not db_team:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="유효하지 않은 초대 코드입니다."
    )

  # 멤버 수 계산
  member_count = await crud_team.get_team_member_count(db, db_team.id)
  team_read = TeamRead(
      id=db_team.id,
      teamCode=db_team.teamCode,
      projectName=db_team.projectName,
      description=db_team.description,
      inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{db_team.inviteCode}",
      member_count=member_count,
      created_at=db_team.created_at
  )

  return {"data": team_read}


@router.post(
    "/join/{invite_code}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def join_team(
    invite_code: str,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  초대 코드(`inviteCode`)를 이용하여 팀에 가입합니다.

  해당 초대 코드가 존재하지 않거나,

  이미 팀에 속해 있는 사용자가 다시 가입하려는 경우 오류를 반환합니다.
  """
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

  # 멤버 수 계산 (가입 후 최신 멤버 수)
  member_count = await crud_team.get_team_member_count(db, db_team.id)
  team_read = TeamRead(
      id=db_team.id,
      teamCode=db_team.teamCode,
      projectName=db_team.projectName,
      description=db_team.description,
      inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{db_team.inviteCode}",
      member_count=member_count,
      created_at=db_team.created_at
  )

  return {"data": team_read}


@router.get(
    "/{team_id}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def get_team(
    team_id: int,
    db: AsyncSession = Depends(get_db_session)
):
  """
  특정 팀의 상세 정보를 조회합니다.

  요청 시 전달된 `team_id`를 기반으로 DB에서 팀 정보를 검색하며,

  해당 팀이 존재하지 않으면 `404 Not Found` 오류를 반환합니다.
  """
  db_team = await crud_team.get_team_by_id(db, team_id)
  if not db_team:
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="팀을 찾을 수 없습니다."
    )

  # 멤버 수 계산 및 팀원 목록 추가
  member_count = await crud_team.get_team_member_count(db, db_team.id)
  members = [TeamMember(id=user.id, name=user.name, email=user.email) for user
             in db_team.users]
  team_read = TeamRead(
      id=db_team.id,
      teamCode=db_team.teamCode,
      projectName=db_team.projectName,
      description=db_team.description,
      inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{db_team.inviteCode}",
      member_count=member_count,
      members=members,
      created_at=db_team.created_at
  )

  return {"data": team_read}


@router.patch(
    "/{team_id}",
    response_model=SuccessResponse[TeamRead],
    tags=TAGS
)
async def update_team(
    team_id: int,
    team_update: TeamUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  특정 팀의 정보를 수정합니다.

  팀 이름(`teamCode`), 프로젝트 이름(`projectName`), 프로젝트 설명(`description`)을 수정할 수 있습니다.

  이 API는 **해당 팀의 팀원만** 호출할 수 있습니다.

  수정하고자 하는 필드만 전달하면 되며, 전달하지 않은 필드는 변경되지 않습니다.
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
        detail="해당 팀을 수정할 권한이 없습니다."
    )

  # teamCode 중복 체크 (변경하려는 경우에만)
  if team_update.teamCode is not None and team_update.teamCode != db_team.teamCode:
    existing_team = await crud_team.get_team_by_team_code(db,
                                                          team_update.teamCode)
    if existing_team:
      raise HTTPException(
          status_code=status.HTTP_400_BAD_REQUEST,
          detail="이미 존재하는 팀 코드입니다."
      )

  # 팀 정보 업데이트
  updated_team = await crud_team.update_team(db, team_id, team_update)
  if not updated_team:
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="팀 정보 수정에 실패했습니다."
    )

  # 멤버 수 계산
  member_count = await crud_team.get_team_member_count(db, updated_team.id)
  team_read = TeamRead(
      id=updated_team.id,
      teamCode=updated_team.teamCode,
      projectName=updated_team.projectName,
      description=updated_team.description,
      inviteCode=f"{FRONTEND_URL_PROD}/teams/join/{updated_team.inviteCode}",
      member_count=member_count,
      created_at=updated_team.created_at
  )

  return {"data": team_read}


@router.delete(
    "/leave/{team_id}",
    response_model=SuccessResponse[dict],
    tags=TAGS
)
async def leave_team(
    team_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  현재 로그인한 사용자가 특정 팀에서 탈퇴합니다.

  해당 팀이 존재하지 않거나, 사용자가 그 팀에 속해 있지 않다면 오류를 반환합니다.

  성공 시 탈퇴 완료 메시지와 `team_id`를 반환합니다.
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
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="해당 팀에 속해있지 않습니다."
    )

  # 팀에서 사용자 제거
  await crud_team.remove_user_from_team(db, user_id, team_id)

  return {"data": {"message": "팀에서 탈퇴했습니다.", "team_id": team_id}}


@router.patch(
    "/{team_id}/invite-url",
    response_model=SuccessResponse[TeamInviteUrl],
    tags=TAGS
)
async def update_team_invite_url(
    team_id: int,
    request: Request,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  해당 팀의 새로운 초대 URL을 생성합니다.

  이 API는 팀에 속한 사용자만 호출할 수 있으며,

  새로운 초대 코드(`inviteCode`)가 생성되어 새로운 URL 형태로 반환됩니다.

  기존 초대 코드는 무효화되고, 새 초대 코드가 DB에 저장됩니다.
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
        detail="해당 팀의 초대 URL을 생성할 권한이 없습니다."
    )

  # 새로운 invite code 생성
  new_invite_code = await crud_team.regenerate_invite_code(db, db_team)

  # 초대 URL 생성
  base_url = FRONTEND_URL_PROD
  invite_url = f"{base_url}/teams/join/{new_invite_code}"

  return {"data": TeamInviteUrl(inviteUrl=invite_url)}


SOURCE_NAMES = {
  TokenSource.NOTION: "노션",
  TokenSource.GITHUB: "GitHub",
  TokenSource.MATTERMOST: "Mattermost",
  TokenSource.JIRA: "jira",
  TokenSource.DISCORD: "Discord",
  TokenSource.SLACK: "Slack"
}


@router.get(
    "/{team_id}/tokens/{source}",
    response_model=SuccessResponse[TokenResponse],
    tags=TAGS
)
async def get_token(
    team_id: int,
    source: TokenSource,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  특정 팀에 저장된 외부 서비스(API)의 연동 토큰을 조회합니다.

  조회 시 해당 팀의 멤버만 접근할 수 있으며,

  토큰이 존재하는지 여부(`has_token`)와 토큰 값(`api_token`)을 반환합니다.

  현재 지원되는 토큰 `source`는 다음 세 가지입니다:

  - `notion`
  - `github`
  - `mattermost`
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
  if not token:
    return {"has_token": False}

  # JIRA일 경우 email, project_name 포함
  data = {"has_token": True, "api_token": token.api_token}
  if source == TokenSource.JIRA:
    data.update(
        {"email": current_user.email, "project_name": token.project_name})

  return data


@router.post(
    "/{team_id}/tokens/{source}",
    response_model=SuccessResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=TAGS
)
async def save_token(
    team_id: int,
    source: TokenSource,
    api_token: Optional[str] = Body(None, embed=True, description="API 토큰"),
    project_name: Optional[str] = Body(None, embed=True),
    channel_id: Optional[str] = Body(None, embed=True),
    webhook_url: Optional[str] = Body(None, embed=True),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session)
):
  """
  특정 팀에 대해 외부 서비스 API 토큰을 저장하거나, 기존 토큰이 있으면 업데이트합니다.

  이 API는 **해당 팀의 팀원만** 호출할 수 있으며,

  `source` 값에 따라 연동 서비스 유형을 지정합니다.

  현재 지원되는 서비스는 아래와 같습니다:

  - `discord`
  - `notion`
  - `github`
  - `mattermost`
  - `jira`
  """
  # 1. 팀 조회 및 권한 확인 (기존과 동일)
  db_team = await crud_team.get_team_by_id(db, team_id)
  if not db_team:
    raise HTTPException(status_code=404, detail="팀을 찾을 수 없습니다.")

  user_id = current_user.id
  is_member = await crud_team.is_user_in_team(db, user_id, team_id)
  if not is_member:
    raise HTTPException(status_code=403,
                        detail=f"해당 팀의 {SOURCE_NAMES[source]} 토큰을 저장할 권한이 없습니다.")

  # =========================================================
  # [수정됨] 소스별 유효성 검사 및 데이터 전처리
  # =========================================================

  # 2-1. JIRA: 이메일, URL(project_name) 필수
  if source == TokenSource.JIRA:
    if not current_user.email or project_name is None:
      raise HTTPException(
          status_code=400,
          detail="Jira 토큰 저장 시 email과 Jira Server URL(project_name)을 모두 제공해야 합니다."
      )

  # 2-2. GitHub: 레포지토리 URL(project_name) 처리
  if source == TokenSource.GITHUB:
    # 토큰이 새로 들어오는 경우, 레포지토리 URL도 확인 권장
    if project_name:
      try:
        # 파싱하여 'owner/repo' 형태로 변환
        clean_repo = extract_github_repo_path(project_name)

        # 간단한 검증: '/'가 포함되어 있어야 owner/repo 구조임
        if "/" not in clean_repo:
          raise ValueError("잘못된 레포지토리 형식")

        # 변환된 값을 project_name 변수에 덮어씌움 -> DB에 이 형태로 저장됨
        project_name = clean_repo

      except Exception:
        raise HTTPException(
            status_code=400,
            detail="올바른 GitHub Repository URL 형식이 아닙니다. (예: https://github.com/owner/repo)"
        )

  # 3. 기존 토큰 조회
  existing_token = await crud_token.get_token_by_team_and_source(db, team_id,
                                                                 source)

  # 4. 저장/업데이트 (파싱된 project_name이 들어감)
  token = await crud_token.create_or_update_token(
      db,
      team_id,
      source,
      api_token=api_token,
      project_name=project_name,  # GitHub인 경우 'SoTaeHo/JavaAlgorhitm'으로 들어감
      channel_id=channel_id,
      webhook_url=webhook_url
  )

  message = f"{SOURCE_NAMES[source]} 토큰이 {'업데이트' if existing_token else '저장'}되었습니다."
  return {"message": message, "team_id": team_id}