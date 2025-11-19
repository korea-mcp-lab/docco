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
  # 1. 입력값 암호화
  encrypted_api_token = encrypt_value(api_token)
  encrypted_project_name = encrypt_value(project_name)
  encrypted_channel_id = encrypt_value(channel_id)
  encrypted_webhook_url = encrypt_value(webhook_url)

  # 2. 기존 토큰 조회 (decrypt=False로 조회하여 암호화된 상태 유지 중요)
  # 만약 get_token_by_team_and_source 함수에 decrypt 인자가 없다면 기본값 사용
  token = await get_token_by_team_and_source(db, team_id, source)

  if token:
    print(f"🔄 [Token Update] Team: {team_id}, Source: {source}")

    # === UPDATE 로직 ===
    if api_token is not None:
      token.api_token = encrypted_api_token

    if channel_id is not None:
      token.channel_id = encrypted_channel_id

    # [수정됨] JIRA 뿐만 아니라 GITHUB도 project_name 컬럼을 업데이트하도록 변경
    if source in (TokenSource.JIRA, TokenSource.GITHUB):
      # project_name이 None이 아닐 때만 업데이트 (기존 값 유지)
      if project_name is not None:
        print(f"   -> Project/Repo Update: {project_name}")
        token.project_name = encrypted_project_name

    # Discord 처리
    if source == TokenSource.DISCORD:
      if webhook_url is not None:
        token.webhook_url = encrypted_webhook_url

  else:
    print(f"✨ [Token Create] Team: {team_id}, Source: {source}")

    # === CREATE 로직 ===

    # [수정됨] 생성 시에도 GITHUB일 경우 project_name을 설정하도록 변경
    input_project_name = None
    if source in (TokenSource.JIRA, TokenSource.GITHUB):
      input_project_name = encrypted_project_name

    token = Token(
        teamId=team_id,
        source=source,
        api_token=encrypted_api_token,
        project_name=input_project_name,
        channel_id=encrypted_channel_id,
        webhook_url=encrypted_webhook_url if source == TokenSource.DISCORD else None
    )
    db.add(token)

  await db.commit()
  await db.refresh(token)

  print(f"✅ [Token Saved] ID: {token.id} 완료")
  return token
