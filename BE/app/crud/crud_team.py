from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func
from datetime import timedelta
from typing import List
from app.models.users import User
from app.models.teams import Team
from app.models.user_team import user_team_association
from app.schemas.teams import TeamCreate, TeamUpdate
from app.core.redis_client import get_redis_client
from app.core.config import settings
import secrets
import string


async def get_team_by_project_name(db, team_code: str):
    stmt = select(Team).where(Team.teamCode == team_code)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()

async def get_team_by_team_code(
    db: AsyncSession,
    team_code: str
) -> Team | None:
    """teamCode로 Team 조회"""
    stmt = select(Team).where(Team.teamCode == team_code)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_team_by_invite_code(
    db: AsyncSession,
    invite_code: str
) -> Team | None:
    """
    초대 코드로 Team 조회
    Redis에서 초대 코드가 유효한지 먼저 확인하고, 유효하면 DB에서 팀 정보 조회  
    """
    redis_client = await get_redis_client()
    redis_key = invite_code

    # Redis에서 초대 코드 확인 (만료 여부 체크)
    team_id = await redis_client.get(redis_key)
    if not team_id:
        # Redis에 없으면 만료되었거나 유효하지 않은 코드
        return None

    # Redis에서 팀 ID를 찾았으면 DB에서 팀 정보 조회
    try:
        team_id_int = int(team_id)
        stmt = select(Team).where(Team.id == team_id_int)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
    except (ValueError, TypeError):
        return None


async def get_team_by_id(
    db: AsyncSession,
    team_id: int
) -> Team | None:
    """team id로 Team 조회"""
    stmt = select(Team).where(Team.id == team_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_team_member_count(
    db: AsyncSession,
    team_id: int
) -> int:
    """팀의 멤버 수 조회"""
    stmt = (
        select(func.count())
        .select_from(user_team_association)
        .where(user_team_association.c.team_id == team_id)
    )
    result = await db.execute(stmt)
    return result.scalar_one()


async def get_teams_by_user(
    db: AsyncSession,
    user_id: int
) -> List[Team]:
    """사용자가 속한 팀 목록 조회"""
    stmt = (
        select(Team)
        .join(Team.users)
        .where(User.id == user_id)
    )
    result = await db.execute(stmt)
    return result.scalars().unique().all()


def generate_invite_code(length: int = 8) -> str:
    """초대 코드 생성 (영문 대소문자 + 숫자)"""
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


async def create_team(
    db: AsyncSession,
    team_in: TeamCreate
) -> Team:
    """
    새 Team 생성 (teamCode, projectName, description, inviteCode 자동 생성)     
    초대 코드는 Redis에 저장되며 설정된 시간 후 만료됩니다.
    """
    redis_client = await get_redis_client()

    # 초대 코드 생성 및 중복 체크 (최대 10번 시도)
    max_attempts = 10
    invite_code = None

    for _ in range(max_attempts):
        candidate_code = generate_invite_code()
        # Redis에서도 중복 체크
        redis_key = candidate_code
        if not await redis_client.exists(redis_key):
            invite_code = candidate_code
            break

    if not invite_code:
        raise Exception("초대 코드 생성에 실패했습니다. 다시 시도해주세요.")    

    db_team = Team(
        teamCode=team_in.teamCode,
        projectName=team_in.projectName,
        description=team_in.description,
        inviteCode=invite_code
    )
    db.add(db_team)
    await db.commit()
    await db.refresh(db_team)

    # Redis에 초대 코드 저장 (키: invite_code, 값: team_id, TTL: 설정된 만료 시간)                                                                      
    invite_code_expires = timedelta(hours=settings.INVITE_CODE_EXPIRE_HOURS)    
    redis_key = invite_code
    await redis_client.setex(
        redis_key,
        int(invite_code_expires.total_seconds()),
        str(db_team.id)  # 팀 ID를 문자열로 저장
    )

    return db_team


async def update_team(
    db: AsyncSession,
    team_id: int,
    team_update: TeamUpdate
) -> Team | None:
    """
    팀 정보 수정 (teamCode, projectName, description)
    변경된 필드만 업데이트합니다.
    """
    db_team = await get_team_by_id(db, team_id)
    if not db_team:
        return None
    
    # 변경된 필드만 업데이트
    update_data = team_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_team, field, value)
    
    await db.commit()
    await db.refresh(db_team)
    return db_team


async def add_user_to_team(
    db: AsyncSession,
    user_id: int,
    team_id: int
) -> User:
    """User를 Team에 추가 (N:M 관계)"""
    # 1) team 미리 가져오기 (세션 바운드 보장)
    team_stmt = (
        select(Team)
        .where(Team.id == team_id)
    )
    db_team = (await db.execute(team_stmt)).scalar_one()

    # 2) user + teams 선로딩
    user_stmt = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.teams))
    )
    user_with_teams = (await db.execute(user_stmt)).scalar_one()

    # 3) 관계 접근 대신 ID 비교로만 처리 (lazy 트리거 방지)
    existing_ids = {t.id for t in user_with_teams.teams}
    if db_team.id not in existing_ids:
        user_with_teams.teams.append(db_team)
        await db.flush()
    await db.commit()
    return user_with_teams


async def remove_user_from_team(
    db: AsyncSession,
    user_id: int,
    team_id: int
) -> User:
    """User를 Team에서 제거 (N:M 관계)"""
    # team 가져오기
    db_team = await get_team_by_id(db, team_id)
    if not db_team:
        return None

    # user + teams 선로딩
    user_stmt = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.teams))
    )
    user_with_teams = (await db.execute(user_stmt)).scalar_one()

    # 팀 제거
    if db_team in user_with_teams.teams:
        user_with_teams.teams.remove(db_team)
        await db.commit()
    return user_with_teams


async def is_user_in_team(
    db: AsyncSession,
    user_id: int,
    team_id: int
) -> bool:
    """사용자가 해당 팀에 속해있는지 확인"""
    user_stmt = (
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.teams))
    )
    result = await db.execute(user_stmt)
    user_with_teams = result.scalar_one_or_none()

    if not user_with_teams:
        return False

    team_ids = {t.id for t in user_with_teams.teams}
    return team_id in team_ids


async def regenerate_invite_code(
    db: AsyncSession,
    team: Team
) -> str:
    """
    팀의 초대 코드 재생성
    기존 초대 코드를 Redis에서 제거하고 새로운 코드 생성
    """
    redis_client = await get_redis_client()

    # 기존 초대 코드를 Redis에서 제거
    old_redis_key = team.inviteCode
    await redis_client.delete(old_redis_key)

    # 새로운 초대 코드 생성 및 중복 체크
    max_attempts = 10
    new_invite_code = None

    for _ in range(max_attempts):
        candidate_code = generate_invite_code()
        redis_key = candidate_code
        if not await redis_client.exists(redis_key):
            new_invite_code = candidate_code
            break

    if not new_invite_code:
        raise Exception("초대 코드 재생성에 실패했습니다. 다시 시도해주세요.")  

    # DB에 새 초대 코드 저장
    team.inviteCode = new_invite_code
    await db.commit()

    # Redis에 새 초대 코드 저장
    invite_code_expires = timedelta(hours=settings.INVITE_CODE_EXPIRE_HOURS)    
    redis_key = new_invite_code
    await redis_client.setex(
        redis_key,
        int(invite_code_expires.total_seconds()),
        str(team.id)
    )

    return new_invite_code

