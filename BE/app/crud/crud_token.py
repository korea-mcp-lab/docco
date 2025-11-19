from typing import Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models.tokens import Token
from app.models.tokens import TokenSource
from app.utils.encryption import encrypt_value, decrypt_value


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
    # <<< 수정됨: token_obj.api_token을 복호화합니다.
    decrypted_token = decrypt_value(token_obj.api_token)
    if token_obj.source and token_obj.api_token:
      dict_key = token_obj.source
      api_tokens_dict[dict_key] = decrypted_token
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
  # encrypt_value 함수가 None은 None으로 반환해줍니다.
  encrypted_api_token = encrypt_value(api_token)
  encrypted_project_name = encrypt_value(project_name)
  encrypted_channel_id = encrypt_value(channel_id)
  encrypted_webhook_url = encrypt_value(webhook_url)

  # 기존 토큰 조회
  token = await get_token_by_team_and_source(db, team_id, source)

  if token:
    # <<< 수정됨: 'api_token is not None' 체크는 유지하고, 암호화된 값을 할당합니다.
    token.api_token = encrypted_api_token if api_token is not None else token.api_token
    token.channel_id = encrypted_channel_id if channel_id is not None else token.channel_id

    if source == TokenSource.JIRA:
      token.project_name = encrypted_project_name if project_name is not None else token.project_name
    if source == TokenSource.DISCORD:
      token.webhook_url = encrypted_webhook_url if webhook_url is not None else token.webhook_url
  else:
    token = Token(
        teamId=team_id,
        source=source,
        api_token=encrypted_api_token,
        project_name=encrypted_project_name if source == TokenSource.JIRA else None,
        channel_id=encrypted_channel_id,
        webhook_url=encrypted_webhook_url if source == TokenSource.DISCORD else None
    )
    db.add(token)

  await db.commit()
  await db.refresh(token)
  print(f"✅ [Token Saved] ID: {token.id} 완료")
  return token
