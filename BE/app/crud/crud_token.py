from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.models.tokens import Token, TokenSource
from typing import Dict, List, Optional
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
    result = await db.execute(
        select(Token).where(Token.teamId == team_id, Token.source == source)
    )

    return result.scalar_one_or_none()


async def create_or_update_token(
    db: AsyncSession,
    team_id: int,
    source: TokenSource,
    api_token: Optional[str] = None,
    project_name: Optional[str] = None,
    channel_id: Optional[str] = None,
    webhook_url: Optional[str] = None
) -> Token:
    """
    토큰 생성 또는 업데이트
    기존 토큰이 있으면 업데이트, 없으면 생성

    Args:
        db: AsyncSession
        team_id: 팀 ID
        source: TokenSource
        api_token: API 토큰 (선택적)
        project_name: JIRA 프로젝트명 (JIRA 전용)
        channel_id: Discord 채널 ID (Discord 전용)
        webhook_url: Discord Webhook URL (Discord 전용)

    Returns:
        Token 객체
    """
    # 기존 토큰 조회
    token = await get_token_by_team_and_source(db, team_id, source)

    if token:
        # 전달된 값이 None이 아니면 업데이트, None이면 기존 값 유지
        token.api_token = api_token if api_token is not None else token.api_token
        if source == TokenSource.JIRA:
            token.project_name = project_name if project_name is not None else token.project_name
        if source == TokenSource.DISCORD:
            token.channel_id = channel_id if channel_id is not None else token.channel_id
            token.webhook_url = webhook_url if webhook_url is not None else token.webhook_url
    else:
        # 새 토큰 생성 시 각 서비스에 맞는 nullable 값만 설정
        token = Token(
            teamId=team_id,
            source=source,
            api_token=api_token,
            project_name=project_name if source == TokenSource.JIRA else None,
            channel_id=channel_id if source == TokenSource.DISCORD else None,
            webhook_url=webhook_url if source == TokenSource.DISCORD else None
        )
        db.add(token)

    await db.commit()
    await db.refresh(token)
    return token