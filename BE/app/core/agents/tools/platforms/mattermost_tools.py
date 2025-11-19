"""
Mattermost Tools - Mattermost REST API를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import httpx
from langchain_core.tools import tool
import logging

from app.core.config import settings
from app.crud import crud_token
from app.db.session import AsyncSessionFactory
from app.models import TokenSource
from app.utils.encryption import decrypt_value

logger = logging.getLogger(__name__)


async def load_mattermost_channel(team_id: int) -> dict:
    """
    DB에서 Mattermost 채널 ID와 bot token 가져오기
    """
    # [수정 2] AsyncSessionFactory()를 호출하면 즉시 세션이 생성되고, 이는 Context Manager입니다.
    async with AsyncSessionFactory() as db:
        try:
            token_obj = await crud_token.get_token_by_team_and_source(
                db=db,
                team_id=team_id,
                source=TokenSource.MATTERMOST
            )

            if not token_obj:
                return {}

            return {
                "channel_id": decrypt_value(token_obj.channel_id),
                "bot_token": settings.MATTERMOST_BOT_TOKEN
            }
        except Exception as e:
            # 에러 발생 시 롤백 (선택 사항, 읽기 전용이라 필수 아님)
            await db.rollback()
            raise e

@tool(parse_docstring=True)
async def mattermost_read_channel(team_id: int, limit: int = 20) -> str:
    """
        Retrieves recent messages from a specific team's Mattermost channel.

        This tool connects to the Mattermost API using the credentials stored for the given team_id.
        It fetches the latest post history, filters out system messages (e.g., join/leave logs),
        and resolves user IDs to usernames for better readability.

        Args:
            team_id (int): The unique identifier of the team in the database. Used to look up the Mattermost channel_id and bot_token. (Example: 15)
            limit (int, optional): The maximum number of messages to retrieve. Defaults to 20. Recommended range is 10-100. (Example: 50)

        Contextual Usage:
            Use this tool when the user asks for a summary of recent discussions (e.g., "What happened in the chat?").
            Use this tool to gather context before generating a reply or performing an action.
            Do NOT use this tool to send messages (use mattermost_send_message instead).
            Precondition: The team must have a valid Mattermost configuration in the database.

        Returns:
            str: A formatted string containing the list of messages or an error description.
            Success Response Example: "💬 Mattermost 채널 메시지 (전체: 15개, 표시: 15개): • [UserA]: Hello team! ..."
            Error Handling: Returns specific error messages starting with ❌ if configuration is missing, channel is empty, or API errors occur.
        """
    logger.info(
        f"========== mattermost_read_channel 호출 (Team: {team_id}, Limit: {limit}) ==========")

    try:
        # 1. 설정 로드
        config = await load_mattermost_channel(team_id)
        channel_id = config.get("channel_id")
        token = config.get("bot_token")

        if not channel_id:
            logger.warning(f"Team {team_id}에 대한 Channel ID가 없습니다.")
            return "❌ Mattermost 채널 ID가 DB에 없습니다."

        # 2. API 호출
        headers = {"Authorization": f"Bearer {token}",
                   "Content-Type": "application/json"}

        async with httpx.AsyncClient(base_url=settings.MATTERMOST_API_URL,
                                     headers=headers, timeout=30.0) as client:
            # 게시글 목록 조회
            response = await client.get(f"/channels/{channel_id}/posts")
            response.raise_for_status()
            data = response.json()

            post_map = data.get("posts", {})
            post_order = data.get("order", [])

            if not post_order:
                logger.info("📭 가져온 메시지가 없습니다 (post_order empty).")
                return f"📭 Mattermost 채널에 메시지가 없습니다."

            logger.info(f"📥 Raw Posts Count: {len(post_order)}")

            # 3. 메시지 파싱 및 사용자명 해석
            all_posts_ids = [pid for pid in post_order if pid in post_map]
            all_posts_ids.reverse()  # 과거 -> 현재 순

            messages = []
            user_cache = {}

            for pid in all_posts_ids:
                post = post_map[pid]

                if post.get('type', '').startswith('system_'):
                    continue

                message_text = post.get('message', '').strip()
                if not message_text:
                    continue

                user_id = post.get('user_id')

                # 사용자명 캐싱 및 조회
                if user_id not in user_cache:
                    try:
                        user_resp = await client.get(f"/users/{user_id}")
                        if user_resp.status_code == 200:
                            user_cache[user_id] = user_resp.json().get(
                                "username", "Unknown")
                        else:
                            user_cache[user_id] = "Unknown"
                    except:
                        user_cache[user_id] = "Unknown"

                author = user_cache[user_id]
                display_message = message_text[:200] + "..." if len(
                    message_text) > 200 else message_text

                messages.append(f"• [{author}]: {display_message}")

            # 4. 결과 제한 및 반환
            if len(messages) > limit:
                messages = messages[-limit:]

            post_count = len(messages)

            # [로그 추가] 최종 파싱된 대화 내용 출력
            logger.info(f"💬 [Mattermost Chat Log - Last {post_count} msgs]")
            for msg in messages:
                logger.info(msg)  # 여기에 실제 대화 내용이 찍힙니다.
            logger.info("============================================")

            if not messages:
                return f"📭 Mattermost 채널에 일반 메시지가 없습니다."

            return f"💬 Mattermost 채널 메시지 (최근 {post_count}개):\n\n" + "\n".join(
                messages)

    except httpx.HTTPStatusError as e:
        error_msg = f"❌ 채널 메시지 조회 실패: {e.response.status_code} - {e.response.text}"
        logger.error(error_msg)
        return error_msg
    except Exception as e:
        logger.error(f"❌ Mattermost 채널 읽기 실패: {str(e)}", exc_info=True)
        return f"❌ Mattermost 채널 읽기 실패: {str(e)}"

@tool(parse_docstring=True)
async def mattermost_send_message(team_id: int, message: str) -> str:
    """
        Sends a message to a specific team's Mattermost channel.

        This tool retrieves the Mattermost configuration (channel ID, bot token) associated with the `team_id`
        from the database and sends the provided text to that channel.

        Args:
            team_id (int): The unique identifier of the team in the database. Used to find the target Mattermost channel. (Example: 15)
            message (str): The content of the message to send. Mattermost supports Markdown (e.g., **bold**, `code`, links). (Example: "Deployment **failed**. Please check the logs.")

        Contextual Usage:
            Use this tool to notify users, reply to questions, or report task results.
            Do NOT use this tool to read messages (use mattermost_read_channel instead).
            If the message is long, consider summarizing it or using code blocks for clarity.

        Returns:
            str: A status message indicating success or failure.
            Success: "✅ Mattermost 메시지 전송 완료..."
            Failure: Returns specific error messages starting with ❌ if configuration is missing or API errors occur.
        """
    channel_id = None  # 에러 핸들링 시 참조를 위해 초기화
    print("========== mattermost_send_message 호출 ==========")
    try:
        # 1. 설정 로드
        data = await load_mattermost_channel(team_id)
        channel_id = data.get("channel_id")
        token = data.get("bot_token")
        print(f"MATTERMOST_BOT_TOKEN : {token}")
        if not channel_id:
            return "❌ Mattermost 채널 ID가 DB에 없습니다."

        # 2. API 요청 준비
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        # 3. 비동기 전송 (httpx.AsyncClient 사용 필수)
        async with httpx.AsyncClient(base_url=settings.MATTERMOST_API_URL,
                                     headers=headers, timeout=30.0) as client:
            payload = {"channel_id": channel_id, "message": message}

            response = await client.post("/posts", json=payload)
            response.raise_for_status()

            post = response.json()
            post_id = post.get("id", "Unknown")

        # 4. 결과 반환
        # 메시지가 너무 길면 결과창에서 잘라서 보여줌
        display_msg = message[:100] + "..." if len(message) > 100 else message
        return f"✅ Mattermost 메시지 전송 완료\n채널 ID: {channel_id}\n메시지 ID: {post_id}\n전송 내용: {display_msg}"

    except httpx.HTTPStatusError as e:
        error_msg = f"❌ 메시지 전송 실패 (채널 ID: {channel_id}): {e.response.status_code} - {e.response.text}"
        logger.error(f"[Mattermost] API 오류: {error_msg}")
        return error_msg

    except Exception as e:
        logger.error(f"[Mattermost] 메시지 전송 실패: {str(e)}", exc_info=True)
        return f"❌ Mattermost 메시지 전송 실패: {str(e)}\n\n로그를 확인하세요."