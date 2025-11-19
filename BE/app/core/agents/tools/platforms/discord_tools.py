"""
Discord Tools - Discord Webhook 및 Bot API를 활용한 메시지 전송 및 조회
"""
import httpx

from app.crud import crud_token
from app.db.session import AsyncSessionFactory
from app.core.config import settings
from app.models import TokenSource
from langchain_core.runnables import RunnableConfig

from app.utils.encryption import decrypt_value
from langchain_core.tools import tool
import requests

async def load_discord_webhook(team_id: int) -> dict:
    """
    Tool 함수에서 공통으로 사용하기 위한 Discord webhook 로더.
    - DB 세션을 인자로 받지 않고 함수 내부에서 생성
    """
    async with AsyncSessionFactory() as db:
        try:
            token_obj = await crud_token.get_token_by_team_and_source(
                db=db,
                team_id=team_id,
                source=TokenSource.DISCORD
            )

            if not token_obj:
                return {}

            return {
                "webhook_url": decrypt_value(token_obj.webhook_url),
                "channel_id": decrypt_value(token_obj.channel_id),
                "bot_token": settings.DISCORD_BOT_TOKEN
            }
        except Exception as e:
            # 필요시 로깅 추가
            raise e

@tool(parse_docstring=True)
async def discord_send_message(message: str, config: RunnableConfig) -> str:
    """
        Sends a text message to a specific team's Discord channel using a Webhook.

        This tool retrieves the Webhook URL associated with the `team_id` from the database
        and sends the provided `message` payload to that URL.

        Args:
            team_id (int): The unique identifier of the team in the database. Used to look up the Webhook URL configuration. (Example: 15)
            message (str): The text content to be sent to the Discord channel. Discord supports Markdown formatting (e.g., **bold**, `code`, > quote). Keep the message concise if possible. (Example: "Hello! The deployment has finished successfully.")

        Contextual Usage:
            Use this tool ONLY when the user explicitly requests to send a message, notification, or alert to Discord.
            Do NOT use this tool to read or retrieve messages.
            If the user asks to "reply" to a previous message, use this tool with the reply content.

        Returns:
            str: A status message indicating success or failure.
            Success: "✅ Discord 전송 성공: {message}"
            Failure (Missing Config): "❌ Team ID {id}에 대한 Discord Webhook URL이 설정되지 않았습니다."
            Failure (Network/API): "❌ Discord 전송 실패 {status_code}: {error_message}"
        """
    print("========== discord_send_message 호출 ==========")
    # 1. Config에서 team_id 추출 (Agent가 주입해줌)
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."
    # 1. DB에서 웹훅 URL 및 설정 로드
    try:
        config = await load_discord_webhook(team_id)
    except Exception as e:
        return f"❌ 설정 로드 중 오류 발생: {str(e)}"

    # 2. 웹훅 URL 확인
    webhook_url = config.get("webhook_url")

    if not webhook_url:
        return f"❌ Team ID {team_id}에 대한 Discord Webhook URL이 설정되지 않았습니다."

    # 3. 메시지 전송 (비동기)
    payload = {"content": message}

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(webhook_url, json=payload)

            if response.status_code in (200, 204):
                return f"✅ Discord 전송 성공: {message}"
            else:
                return f"❌ Discord 전송 실패 {response.status_code}: {response.text}"

    except Exception as e:
        return f"❌ Discord 통신 오류: {str(e)}"


@tool(parse_docstring=True)
async def discord_get_messages(
    config: RunnableConfig,
    limit: int = 50
) -> str:
    """
        Retrieves recent messages from a specific team's Discord channel.

        This tool connects to the Discord API using the credentials stored for the given team_id.
        It fetches the latest message history, including author, timestamp, and content.

        Args:
            team_id (int): The unique identifier of the team in the database. Used to look up the Discord channel_id and bot_token. (Example: 15)
            limit (int, optional): The number of messages to retrieve. Defaults to 50. Must be between 1 and 100. (Example: 10)

        Contextual Usage:
            Use this tool when the user asks for a summary of recent chats (e.g., "What are they talking about?", "Summarize the last 10 messages").
            Use this tool to get context before performing an action like summarization or sentiment analysis.
            Do NOT use this tool to send messages (use discord_send_message instead).
            Precondition: The team must have a valid Discord channel_id and bot_token stored in the database.

        Returns:
            str: A formatted string containing the list of messages or an error description.
            Success Response Format: "📬 Recent {count} messages (Channel: {channel_id}): • [UserA] (2024-01-01): Hello world..."
            Error Handling: Returns specific error messages starting with ❌ if configuration is missing, permission is denied (403), channel not found (404), or token is invalid (401).
        """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."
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