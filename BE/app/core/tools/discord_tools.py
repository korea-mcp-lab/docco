"""
Discord Tools - config 기반 토큰 관리
"""
from typing import Optional
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
import requests
from app.models.tokens import TokenSource


@tool
def discord_send_webhook(message: str, config: RunnableConfig) -> str:
    """Discord Webhook을 통해 메시지를 전송합니다.
    
    Args:
        message: 전송할 메시지 내용
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        전송 결과 메시지
    """
    try:
        api_tokens = config.get("configurable", {}).get("api_tokens", {})
        webhook_url = api_tokens.get(TokenSource.DISCORD)
        
        if not webhook_url:
            return "❌ Discord Webhook URL이 설정되지 않았습니다."
        
        response = requests.post(
            webhook_url,
            json={"content": message}
        )
        
        if response.status_code == 204:
            return f"✅ Discord 메시지 전송 성공: {message[:50]}..."
        else:
            return f"❌ Discord 메시지 전송 실패: {response.status_code} - {response.text}"
            
    except Exception as e:
        return f"❌ Discord 메시지 전송 중 오류: {str(e)}"


@tool
def discord_get_messages(
    channel_id: str,
    limit: int,
    config: RunnableConfig
) -> str:
    """Discord 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel_id: 메시지를 조회할 채널 ID
        limit: 가져올 메시지 수 (기본값: 50, 최대: 100)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        조회된 메시지 목록
    """
    try:
        api_tokens = config.get("configurable", {}).get("api_tokens", {})
        bot_token = api_tokens.get(TokenSource.DISCORD_BOT)
        
        if not bot_token:
            return "❌ Discord Bot Token이 설정되지 않았습니다."
        
        headers = {
            "Authorization": f"Bot {bot_token}",
            "Content-Type": "application/json"
        }
        
        url = f"https://discord.com/api/v10/channels/{channel_id}/messages"
        params = {"limit": min(limit, 100)}
        
        response = requests.get(url, headers=headers, params=params)
        
        if response.status_code == 200:
            messages = response.json()
            
            if not messages:
                return "🔍 메시지가 없습니다."
            
            result = f"📬 Discord 채널 메시지 ({len(messages)}개):\n\n"
            
            for msg in reversed(messages[:20]):
                author = msg.get("author", {}).get("username", "Unknown")
                content = msg.get("content", "")
                result += f"• [{author}]: {content[:100]}\n"
            
            return result
        elif response.status_code == 403:
            return "❌ Discord 권한 부족: 해당 채널에 접근할 수 없습니다."
        elif response.status_code == 404:
            return f"❌ 채널을 찾을 수 없습니다: {channel_id}"
        else:
            return f"❌ Discord API 오류: {response.status_code} - {response.text}"
            
    except Exception as e:
        return f"❌ Discord 메시지 조회 중 오류: {str(e)}"
