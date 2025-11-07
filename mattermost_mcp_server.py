import os
import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP
from typing import List, Dict, Any
from datetime import datetime

load_dotenv()

mcp = FastMCP("Mattermost MCP Server")

# MATTERMOST_API_URL = os.getenv("MATTERMOST_API_URL")
MATTERMOST_API_URL = "https://k13a404.p.ssafy.io/mattermost"
# MATTERMOST_TOKEN = os.getenv("57g1jumknfgfppu8ci6j4646ze")
MATTERMOST_TOKEN = "57g1jumknfgfppu8ci6j4646ze"

# 사용자 정보 캐시
user_cache = {}

async def _get_user_info(user_id: str) -> dict:
    if user_id in user_cache:
        return user_cache[user_id]

    if not MATTERMOST_API_URL or not MATTERMOST_TOKEN:
        return {"username": "Unknown User"}

    api_url = f"{MATTERMOST_API_URL}/api/v4/users/{user_id}"
    headers = {"Authorization": f"Bearer {MATTERMOST_TOKEN}"}

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(api_url, headers=headers)
            response.raise_for_status()
            user_data = response.json()
            user_cache[user_id] = user_data
            return user_data
        except (httpx.HTTPStatusError, httpx.RequestError):
            return {"username": "Unknown User"}

async def _get_posts_impl(channel_id: str) -> Dict[str, Any]:
    """지정된 채널의 게시물 목록을 가져옵니다 (구현부)"""
    if not MATTERMOST_API_URL or not MATTERMOST_TOKEN:
        return {"error": "Mattermost API URL or Token is not configured."}

    api_url = f"{MATTERMOST_API_URL}/api/v4/channels/{channel_id}/posts"
    headers = {"Authorization": f"Bearer {MATTERMOST_TOKEN}"}

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(api_url, headers=headers)
            response.raise_for_status()
            posts_data = response.json()

            # 파싱 로직 추가
            if 'order' not in posts_data or 'posts' not in posts_data:
                return {"error": "Invalid post data format", "data": posts_data}

            post_order = posts_data.get('order', [])
            posts = posts_data.get('posts', {})
            
            parsed_posts = []
            for post_id in reversed(post_order):
                post = posts.get(post_id)
                if not post:
                    continue

                user_id = post.get('user_id')
                user_info = await _get_user_info(user_id)
                username = user_info.get('username', 'Unknown')

                message = post.get('message', '')
                
                create_at_ts = post.get('create_at', 0) / 1000
                create_at_dt = datetime.fromtimestamp(create_at_ts).strftime('%Y-%m-%d %H:%M:%S')

                parsed_posts.append(
                    f"[{create_at_dt}] {username}: {message}"
                )
            
            return {"ok": True, "posts": "\n".join(parsed_posts)}

        except httpx.HTTPStatusError as e:
            return {"ok": False, "error": f"API Error: {e.response.status_code} {e.response.text}"}
        except httpx.RequestError as e:
            return {"ok": False, "error": f"Request Error: {str(e)}"}

@mcp.tool
async def get_channel_posts(channel_id: str) -> str:
    """
    Mattermost 채널의 최근 게시물 목록을 가져와서 보기 좋은 텍스트로 반환합니다.
    LLM이 Mattermost 채널의 대화 내용을 파악해야 할 때 사용합니다.

    Args:
        channel_id: 게시물을 가져올 Mattermost 채널의 ID.
    
    Returns:
        채팅 기록 문자열 또는 에러 메시지.
    """
    result = await _get_posts_impl(channel_id)
    if result.get("ok"):
        return result.get("posts", "")
    return f"Error: {result.get('error')}"

async def _send_notification_impl(channel_id: str, message: str) -> Dict[str, Any]:
    """지정된 채널로 메시지를 전송합니다 (구현부)"""
    if not MATTERMOST_API_URL or not MATTERMOST_TOKEN:
        return {"error": "Mattermost API URL or Token is not configured."}

    api_url = f"{MATTERMOST_API_URL}/api/v4/posts"
    headers = {"Authorization": f"Bearer {MATTERMOST_TOKEN}"}
    payload = {"channel_id": channel_id, "message": message}

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(api_url, headers=headers, json=payload)
            response.raise_for_status()
            return {"ok": True, "post_id": response.json().get("id")}
        except httpx.HTTPStatusError as e:
            return {"ok": False, "error": f"API Error: {e.response.status_code} {e.response.text}"}
        except httpx.RequestError as e:
            return {"ok": False, "error": f"Request Error: {str(e)}"}

@mcp.tool
async def send_notification(channel_id: str, message: str) -> str:
    """
    Mattermost 채널에 알림 메시지를 전송합니다.
    LLM이 특정 채널에 정보를 전달하거나 작업 완료를 알려야 할 때 사용합니다.

    Args:
        channel_id: 메시지를 보낼 Mattermost 채널의 ID.
        message: 전송할 메시지 내용.
    
    Returns:
        성공 시 "Message sent successfully.", 실패 시 에러 메시지.
    """
    result = await _send_notification_impl(channel_id, message)
    if result.get("ok"):
        return "Message sent successfully."
    return f"Error: {result.get('error')}"

