"""
Discord Tools - Discord Webhook 및 Bot API를 활용한 메시지 전송 및 조회
"""
from langchain_core.tools import tool
import requests

from app.crud import crud_token
from app.db.session import get_db_session
from app.models import TokenSource
from app.core.config import Settings
import os 

DISCORD_WEBHOOK_URL=os.getenv("DISCORD_WEBHOOK_URL")
DISCORD_CHANNEL_ID=os.getenv("DISCORD_CHANNEL_ID")
DISCORD_BOT_TOKEN=os.getenv("DISCORD_BOT_TOKEN")

async def load_discord_webhook(team_id: int) -> dict:
    """
    Tool 함수에서 공통으로 사용하기 위한 Discord webhook 로더.
    - DB 세션을 인자로 받지 않고 함수 내부에서 생성
    """
    async with get_db_session() as db:
        token_obj = await crud_token.get_token_by_team_and_source(
            db=db,
            team_id=team_id,
            source=TokenSource.DISCORD
        )

        if not token_obj:
            return {}

        return {
            "webhook_url": token_obj.webhook_url,
            "channel_id": token_obj.channel_id,
            "bot_token": Settings.DISCORD_BOT_TOKEN
        }

from langchain_core.tools import tool
import requests
import os

DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/1433468237244403803/mLeh8J6w3CEdBMUqPIZ3L21vopT1oTCnmWC4bRBRldLtOIig7qNKO3_VAfGjqcDrz0Rw"

@tool
def discord_send_message(team_id: int, message: str) -> str:
    """Discord Webhook으로 메시지를 전송합니다."""

    if not DISCORD_WEBHOOK_URL:
        return "❌ DISCORD_WEBHOOK_URL이 없습니다."

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json={"content": message})
        if response.status_code in (200, 204):
            return f"✅ Discord 전송 성공: {message}"
        return f"❌ Discord 전송 실패 {response.status_code}: {response.text}"
    except Exception as e:
        return f"❌ Discord 오류: {e}"


@tool
async def discord_get_messages(
    team_id: int,
    limit: int = 50,
) -> str:
    """Discord 채널의 최근 메시지를 조회합니다.

    Args:
        team_id: 팀의 ID
        channel_id: 메시지를 조회할 채널 ID. DB에 저장된 channel_id를 사용하려면 생략 가능
        limit: 가져올 메시지 수 (기본값: 50, 최대: 100)
        bot_token: Discord Bot Token. DB에 저장된 bot_token을 사용하려면 생략 가능

    Returns:
        조회된 메시지 목록
    """
    try:
        # DB에서 팀의 Discord 정보 로드
        tokens = await load_discord_webhook(team_id)

        channel_id = tokens.get("channel_id")
        bot_token = tokens.get("bot_token")

        if not channel_id:
            return "❌ Discord 채널 ID가 없습니다. DB에 저장된 channel_id를 확인하세요."

        if not bot_token:
            return "❌ Discord Bot Token이 없습니다. DB에 저장된 bot_token을 확인하세요."

        headers = {
            "Authorization": f"Bot {bot_token}",
            "Content-Type": "application/json"
        }

        url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
        params = {"limit": min(limit, 100)}  # 최대 100개로 제한

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 200:
            messages = response.json()
            result = f"📬 최근 {len(messages)}개의 메시지 (채널: {channel_id}):\n\n"
            for msg in messages:
                author = msg.get("author", {}).get("username", "Unknown")
                content = msg.get("content", "")
                timestamp = msg.get("timestamp", "")
                result += f"• [{author}] ({timestamp[:10]}): {content[:100]}...\n"
            return result

        elif response.status_code == 401:
            return "❌ Discord Bot Token이 유효하지 않습니다."
        elif response.status_code == 403:
            return "❌ 권한 부족: 이 채널에 접근할 수 없습니다."
        elif response.status_code == 404:
            return "❌ 채널을 찾을 수 없습니다."
        else:
            return f"❌ 조회 실패: {response.status_code} - {response.text}"

    except Exception as e:
        return f"❌ Discord 메시지 조회 중 오류: {str(e)}"