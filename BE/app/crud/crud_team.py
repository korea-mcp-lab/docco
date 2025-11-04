from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from app.models.users import User
from app.models.teams import Team
import secrets
import string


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
    """초대 코드로 Team 조회"""
    stmt = select(Team).where(Team.inviteCode == invite_code)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_team_by_id(
    db: AsyncSession,
    team_id: int
) -> Team | None:
    """team id로 Team 조회"""
    stmt = select(Team).where(Team._id == team_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


def generate_invite_code(length: int = 8) -> str:
    """초대 코드 생성 (영문 대소문자 + 숫자)"""
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))


async def create_team(
    db: AsyncSession,
    team_code: str,
    project_name: str
) -> Team:
    """새 Team 생성 (teamCode, projectName, inviteCode 자동 생성)"""
    # 초대 코드 생성 및 중복 체크 (최대 10번 시도)
    max_attempts = 10
    invite_code = None
    
    for _ in range(max_attempts):
        candidate_code = generate_invite_code()
        existing_team = await get_team_by_invite_code(db, candidate_code)
        if not existing_team:
            invite_code = candidate_code
            break
    
    if not invite_code:
        raise Exception("초대 코드 생성에 실패했습니다. 다시 시도해주세요.")
    
    db_team = Team(
        teamCode=team_code,
        projectName=project_name,
        inviteCode=invite_code
    )
    db.add(db_team)
    await db.commit()
    await db.refresh(db_team)
    return db_team


async def add_user_to_team(
    db: AsyncSession,
    user: User,
    team: Team
) -> User:
    """User를 Team에 추가 (N:M 관계)"""
    # user._id를 먼저 안전하게 가져옴
    user_id = user._id
    
    # user.teams 접근 시 lazy loading 방지를 위해 eager loading 사용
    stmt = select(User).where(User._id == user_id).options(selectinload(User.teams))
    result = await db.execute(stmt)
    user_with_teams = result.scalar_one()
    
    if team not in user_with_teams.teams:
        user_with_teams.teams.append(team)
        await db.commit()
        await db.refresh(user_with_teams)
    return user_with_teams


async def remove_user_from_team(
    db: AsyncSession,
    user: User,
    team: Team
) -> User:
    """User를 Team에서 제거 (N:M 관계)"""
    # user._id를 먼저 안전하게 가져옴
    user_id = user._id
    
    # user.teams 접근 시 lazy loading 방지를 위해 eager loading 사용
    stmt = select(User).where(User._id == user_id).options(selectinload(User.teams))
    result = await db.execute(stmt)
    user_with_teams = result.scalar_one()
    
    if team in user_with_teams.teams:
        user_with_teams.teams.remove(team)
        await db.commit()
        await db.refresh(user_with_teams)
    return user_with_teams


async def set_user_teams(
    db: AsyncSession,
    user: User,
    teams: list[Team]
) -> User:
    """User의 팀 목록을 설정 (기존 팀 제거 후 새 팀 추가)"""
    # user._id를 먼저 안전하게 가져옴
    user_id = user._id
    
    # lazy loading 방지를 위해 user를 eager loading으로 다시 로드
    stmt = select(User).where(User._id == user_id).options(selectinload(User.teams))
    result = await db.execute(stmt)
    user_with_teams = result.scalar_one()
    
    # 기존 팀 관계 제거 후 새 팀 할당
    user_with_teams.teams.clear()
    user_with_teams.teams.extend(teams)
    
    await db.commit()
    # refresh 시 teams를 명시적으로 지정하지 않고 전체 refresh
    await db.refresh(user_with_teams)
    return user_with_teams

