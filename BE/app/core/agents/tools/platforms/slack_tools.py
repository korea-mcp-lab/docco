"""
Slack Tools - Slack API를 활용한 메시지 전송 및 채널 관리
"""
import os
import logging
from typing import Optional
from langchain_core.tools import tool
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from dotenv import load_dotenv

from app.core.config import Settings
from app.crud import crud_token
from app.db.session import get_db_session
from app.models import TokenSource

load_dotenv()

logger = logging.getLogger(__name__)


async def get_slack_client(team_id: int) -> str:
    """Slack WebClient 생성"""
    async with get_db_session() as db:
        token_obj = await crud_token.get_token_by_team_and_source(
            db=db,
            team_id=team_id,
            source=TokenSource.SLACK
        )

        if not token_obj:
            return None

        return token_obj.channel_id


@tool
def slack_post_message(
    channel_id: str,
    text: str,
) -> str:
    """Slack 채널에 메시지를 전송합니다.

    Args:
        channel_id: db에서 가져온 slack 채널 id
        text: 전송할 메시지 내용
        token: Slack Bot Token. .env의 SLACK_BOT_TOKEN을 사용하려면 생략 가능

    Returns:
        전송 결과 메시지
    """

    try:
        bot_token = Settings.SLACK_BOT_TOKEN
        if not bot_token:
            return "❌ SLACK_BOT_TOKEN이 설정되어 있지 않습니다 (.env 확인)."

        if not channel_id:
            return "❌ channel 파라미터가 비어 있습니다."

        client = WebClient(token=bot_token)

        # Slack 메시지 전송
        response = client.chat_postMessage(
            channel=channel_id,
            text=text
        )

        if not response.get("ok"):
            error = response.get("error", "unknown_error")
            return f"❌ Slack 메시지 전송 실패: {error}"

        sent_channel = response.get("channel", channel_id)
        return f"✅ Slack 메시지 전송 성공 (채널: {sent_channel})"

    except SlackApiError as e:
        error_code = e.response.get("error", "unknown")

        if error_code == "channel_not_found":
            return f"❌ 채널을 찾을 수 없습니다: {channel_id}"
        if error_code == "not_in_channel":
            return "❌ Bot이 이 채널에 추가되지 않았습니다. Slack에서 '/invite @봇이름' 실행하세요."
        if error_code == "missing_scope":
            needed = e.response.get("needed", "chat:write")
            return (
                f"❌ Bot 권한 부족 (필요: {needed})\n\n"
                f"⚠️ 해결 방법:\n"
                f"1. https://api.slack.com/apps 이동\n"
                f"2. 앱 선택 → OAuth & Permissions\n"
                f"3. 필요한 권한 추가\n"
                f"4. ⭐ 반드시 'Reinstall to Workspace' 클릭\n"
            )
        if error_code == "invalid_auth":
            return "❌ SLACK_BOT_TOKEN이 유효하지 않습니다."

        return f"❌ Slack API 오류: {error_code}"

    except Exception as e:
        return f"❌ Slack 메시지 전송 중 오류: {str(e)}"

@tool
def slack_get_channel_messages(channel_id: str, limit: int = 50) -> str:
    """Slack 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel_id: db에서 가져온 slack 채널 id
        limit: 조회할 메시지 수 (기본값: 50)
    
    Returns:
        메시지 목록
    """
    try:
        slack_token = os.getenv("SLACK_BOT_TOKEN")
        if not slack_token:
            return "❌ SLACK_BOT_TOKEN이 설정되지 않았습니다."

        client = WebClient(token=slack_token)

        # 🚀 바로 채널 메시지 조회 (ID만 사용)
        response = client.conversations_history(channel=channel_id, limit=limit)

        if not response["ok"]:
            return f"❌ 메시지 조회 실패: {response}"

        messages = response["messages"]
        result = f"📬 Slack 채널(ID: {channel_id})의 최근 {len(messages)}개 메시지:\n\n"

        for msg in reversed(messages[:20]):  # 최신순 20개만
            user_id = msg.get("user", "Unknown")
            text = msg.get("text", "")

            # 사용자 이름 조회
            try:
                user_info = client.users_info(user=user_id)
                username = user_info["user"]["real_name"]
            except Exception:
                username = user_id

            result += f"• [{username}]: {text[:100]}\n"

        return result

    except Exception as e:
        return f"❌ Slack 메시지 조회 중 오류: {str(e)}"


@tool
def slack_send_message(channel_id: str, message: str) -> str:
    """
    Slack 채널에 메시지를 전송합니다.

    Args:
        channel_id: Slack 채널 ID (예: C1234567890)
        message: 전송할 메시지 내용

    Returns:
        전송 결과 메시지 또는 오류 메시지
    """
    try:
        client = get_slack_client()

        if not channel_id or not channel_id.startswith("C"):
            return "❌ 유효한 Slack 채널 ID가 아닙니다. (예: C1234567890)"

        response = client.chat_postMessage(
            channel=channel_id,
            text=message
        )

        if not response.get("ok"):
            error = response.get("error", "unknown_error")
            return f"❌ Slack 메시지 전송 실패: {error}"

        return f"✅ Slack 메시지 전송 성공 (채널 ID: {channel_id})"

    except SlackApiError as e:
        error_code = e.response.get("error", "unknown")

        if error_code == "channel_not_found":
            return f"❌ 채널을 찾을 수 없습니다 (ID: {channel_id})"

        if error_code == "not_in_channel":
            return (
                "❌ Bot이 해당 채널에 추가되지 않았습니다.\n"
                "Slack에서 `/invite @your_bot_name` 명령어를 실행하세요."
            )

        if error_code == "missing_scope":
            needed = e.response.get("needed", "chat:write")
            return (
                f"❌ Bot 권한 부족 (필요 권한: {needed})\n"
                "⚠️ Slack 앱 페이지에서 권한을 추가한 뒤 반드시 'Reinstall to Workspace'를 눌러야 합니다."
            )

        if error_code == "invalid_auth":
            return "❌ SLACK_BOT_TOKEN이 유효하지 않습니다. .env를 확인하세요."

        return f"❌ Slack API 오류: {error_code}"

    except Exception as e:
        return f"❌ Slack 메시지 전송 중 오류: {str(e)}"