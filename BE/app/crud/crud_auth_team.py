from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from fastapi import HTTPException, status 
from app.models.user_team import user_team_association

async def verify_team_membership(db: AsyncSession, team_id: int, user_id: int):
    """
    사용자가(user_id)가 해당 팀(team_id)의 멤버인지 user_team_association 
    N:M 매핑 테이블을 직접 쿼리하여 확인합니다.
    실패 시 403 Forbidden 예외를 발생시킵니다.
    """
    
    stmt = select(user_team_association.c.user_id).where(
        user_team_association.c.user_id == user_id,
        user_team_association.c.team_id == team_id
    )
    
    result = await db.execute(stmt)
    is_member = result.scalars().first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="해당 팀에 접근할 권한이 없습니다."
        )