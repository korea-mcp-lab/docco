"""
Mattermost Tools - Mattermost REST API를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import os
from typing import Optional, List, Dict, Any
import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool
import logging

from app.core.config import Settings
from app.crud import crud_token
from app.db.session import get_db_session
from app.models import TokenSource

logger = logging.getLogger(__name__)


async def load_mattermost_channel(team_id: int) -> dict:
    """
    DB에서 Mattermost 채널 ID와 bot token 가져오기
    """
    async with get_db_session() as db:
        token_obj = await crud_token.get_token_by_team_and_source(
            db=db,
            team_id=team_id,
            source=TokenSource.MATTERMOST
        )
        if not token_obj:
            return {}
        return {
            "channel_id": token_obj.channel_id,
            "bot_token": Settings.MATTERMOST_BOT_TOKEN
        }


@tool
async def mattermost_read_channel(team_id: int, limit: int = 50) -> str:
    """
    Mattermost 채널의 최근 메시지를 읽습니다.

    Args:
        team_id: 팀 ID (DB에서 channel_id를 조회)
        limit: 가져올 메시지 수 (기본값: 50)

    Returns:
        채널 메시지 목록
    """
    try:
        data = await load_mattermost_channel(team_id)
        channel_id = data.get("channel_id")
        token = data.get("bot_token")

        if not channel_id:
            return "❌ Mattermost 채널 ID가 DB에 없습니다."

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        with httpx.Client(base_url=Settings.MATTERMOST_API_URL, headers=headers, timeout=30.0) as client:
            response = client.get(f"/channels/{channel_id}/posts")
            response.raise_for_status()
            data = response.json()

        post_map = data.get("posts", {})
        post_order = data.get("order", [])

        if not post_order:
            return f"📭 Mattermost 채널에 메시지가 없습니다."

        # 시간순 정렬
        all_posts = [post_map[pid] for pid in post_order if pid in post_map]
        all_posts.reverse()

        messages = []
        user_cache = {}
        post_count = 0

        for post in all_posts:
            if post.get('type', '').startswith('system_'):
                continue
            message_text = post.get('message', '').strip()
            if not message_text:
                continue

            user_id = post.get('user_id')
            if user_id not in user_cache:
                try:
                    with httpx.Client(base_url=Settings.MATTERMOST_API_URL, headers=headers) as c:
                        user_resp = c.get(f"/users/{user_id}")
                        user_resp.raise_for_status()
                        user_cache[user_id] = user_resp.json().get("username", "Unknown")
                except:
                    user_cache[user_id] = "Unknown"

            author = user_cache[user_id]
            display_message = message_text[:200] + "..." if len(message_text) > 200 else message_text
            messages.append(f"• [{author}]: {display_message}")
            post_count += 1

            if post_count >= 20:
                break

        if not messages:
            return f"📭 Mattermost 채널에 일반 메시지가 없습니다."

        return f"💬 Mattermost 채널 메시지 (전체: {len(all_posts)}개, 표시: {post_count}개):\n\n" + "\n".join(messages)

    except httpx.HTTPStatusError as e:
        return f"❌ 채널 메시지 조회 실패: {e.response.status_code} - {e.response.text}"
    except Exception as e:
        return f"❌ Mattermost 채널 읽기 실패: {str(e)}"


@tool
async def mattermost_send_message(team_id: int, message: str) -> str:
    """
    Mattermost 채널에 메시지를 전송합니다.

    Args:
        team_id: 팀 ID (DB에서 채널 ID 조회)
        message: 전송할 메시지 내용

    Returns:
        전송 결과
    """
    try:
        data = await load_mattermost_channel(team_id)
        channel_id = data.get("channel_id")
        token = data.get("bot_token")

        if not channel_id:
            return "❌ Mattermost 채널 ID가 DB에 없습니다."

        headers = {"Authorization": f"Bearer {token}",
                   "Content-Type": "application/json"}

        with httpx.Client(base_url=Settings.MATTERMOST_API_URL, headers=headers,
                          timeout=30.0) as client:
            payload = {"channel_id": channel_id, "message": message}
            response = client.post("/posts", json=payload)
            response.raise_for_status()
            post = response.json()
            post_id = post.get("id", "Unknown")

        return f"✅ Mattermost 메시지 전송 완료\n채널 ID: {channel_id}\n메시지 ID: {post_id}\n전송 내용: {message[:100]}{'...' if len(message) > 100 else ''}"

    except httpx.HTTPStatusError as e:
        logger.error(
            f"[Mattermost] API 오류 (채널: {channel_id}): {e.response.status_code}")
        return f"❌ 메시지 전송 실패 (채널 ID: {channel_id}): {e.response.status_code} - {e.response.text}"
    except Exception as e:
        logger.error(f"[Mattermost] 메시지 전송 실패: {str(e)}", exc_info=True)
        return f"❌ Mattermost 메시지 전송 실패: {str(e)}\n\n로그를 확인하세요."