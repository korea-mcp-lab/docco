from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.tokens import Token, TokenSource
from typing import Dict, List
from app.models.tokens import TokenSource

async def get_tokens_by_team(
    db: AsyncSession,
    team_id: int
) -> Dict[TokenSource, str]:
    """팀 ID로 모든 토큰 조회"""
    stmt = select(Token).where(Token.teamId == team_id)
    result = await db.execute(stmt)
    
    all_tokens_list: List[Token] = result.scalars().all()
    api_tokens_dict: Dict[TokenSource, str] = {}

    for token_obj in all_tokens_list:
        if token_obj.source and token_obj.api_token:
            dict_key = token_obj.source
            api_tokens_dict[dict_key] = token_obj.api_token

    return api_tokens_dict

async def get_token_by_team_and_source(
    db: AsyncSession,
    team_id: int,
    source: TokenSource
) -> Token | None:
    """팀 ID와 소스로 토큰 조회"""
    stmt = select(Token).where(
        Token.teamId == team_id,
        Token.source == source
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def create_or_update_token(
    db: AsyncSession,
    team_id: int,
    source: TokenSource,
    api_token: str
) -> Token:
    """
    토큰 생성 또는 업데이트
    기존 토큰이 있으면 업데이트, 없으면 생성
    """
    # 기존 토큰 조회
    existing_token = await get_token_by_team_and_source(db, team_id, source)
    
    if existing_token:
        # 기존 토큰 업데이트
        existing_token.api_token = api_token
        await db.commit()
        await db.refresh(existing_token)
        return existing_token
    else:
        # 새 토큰 생성
        new_token = Token(
            teamId=team_id,
            source=source,
            api_token=api_token
        )
        db.add(new_token)
        await db.commit()
        await db.refresh(new_token)
        return new_token

