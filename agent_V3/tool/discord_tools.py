"""
Discord Tools - Discord Webhook 및 Bot API를 활용한 메시지 전송 및 조회
"""
import os
from typing import Optional
from langchain_core.tools import tool
import requests
from dotenv import load_dotenv

load_dotenv()

@tool
def discord_send_message(
    message: str,
    webhook_url: Optional[str] = None
) -> str:
    """Discord 채널에 메시지를 전송합니다.
    
    Args:
        message: 전송할 메시지 내용
        webhook_url: Discord Webhook URL. .env의 DISCORD_WEBHOOK_URL을 사용하려면 생략 가능
    
    Returns:
        전송 결과 메시지
    """
    try:
        # webhook_url이 없으면 환경변수에서 가져오기
        url = webhook_url or os.getenv("DISCORD_WEBHOOK_URL")
        
        if not url:
            return "❌ Discord Webhook URL이 제공되지 않았습니다. webhook_url 파라미터를 제공하거나 .env에 DISCORD_WEBHOOK_URL을 설정하세요."
        
        response = requests.post(
            url,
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
    channel_id: Optional[str] = None,
    limit: int = 50,
    bot_token: Optional[str] = None
) -> str:
    """Discord 채널의 최근 메시지를 조회합니다.
    
    Args:
        channel_id: 메시지를 조회할 채널 ID. .env의 DISCORD_CHANNEL_ID를 사용하려면 생략 가능
        limit: 가져올 메시지 수 (기본값: 50, 최대: 100)
        bot_token: Discord Bot Token. .env의 DISCORD_BOT_TOKEN을 사용하려면 생략 가능
    
    Returns:
        조회된 메시지 목록
    """
    try:
        # 환경변수에서 가져오기
        target_channel_id = channel_id or os.getenv("DISCORD_CHANNEL_ID")
        token = bot_token or os.getenv("DISCORD_BOT_TOKEN")
        
        if not target_channel_id:
            return "❌ Discord 채널 ID가 제공되지 않았습니다. channel_id 파라미터를 제공하거나 .env에 DISCORD_CHANNEL_ID를 설정하세요."
        
        if not token:
            return "❌ Discord Bot Token이 제공되지 않았습니다. bot_token 파라미터를 제공하거나 .env에 DISCORD_BOT_TOKEN을 설정하세요."
        
        # Discord API 호출
        headers = {
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json"
        }
        
        url = f"https://discord.com/api/v10/channels/{target_channel_id}/messages"
        params = {"limit": min(limit, 100)}  # 최대 100개로 제한
        
        response = requests.get(url, headers=headers, params=params)
        
        if response.status_code == 200:
            messages = response.json()
            result = f"📬 최근 {len(messages)}개의 메시지 (채널 ID: {target_channel_id}):\n\n"
            
            for msg in messages:
                author = msg.get('author', {}).get('username', 'Unknown')
                content = msg.get('content', '')
                timestamp = msg.get('timestamp', '')
                result += f"• [{author}] ({timestamp[:10]}): {content[:100]}...\n"
            
            return result
        elif response.status_code == 401:
            return "❌ Discord Bot Token이 유효하지 않습니다."
        elif response.status_code == 403:
            return "❌ 해당 채널에 접근 권한이 없습니다. Bot에 필요한 권한을 부여했는지 확인하세요."
        elif response.status_code == 404:
            return "❌ 채널을 찾을 수 없습니다. 채널 ID를 확인하세요."
        else:
            return f"❌ Discord 메시지 조회 실패: {response.status_code} - {response.text}"
            
    except Exception as e:
        return f"❌ Discord 메시지 조회 중 오류: {str(e)}"
