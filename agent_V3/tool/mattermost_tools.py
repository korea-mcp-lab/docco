"""
Mattermost Tools - Mattermost SDK를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import os
from typing import Optional, List, Dict, Any
from mattermostdriver import Driver
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()


def get_mattermost_client() -> Driver:
    """Mattermost 클라이언트 초기화"""
    server = os.getenv("MATTERMOST_URL")
    token = os.getenv("MATTERMOST_TOKEN")
    
    if not all([server, token]):
        raise ValueError("MATTERMOST_URL, MATTERMOST_TOKEN이 설정되지 않았습니다.")
    
    driver = Driver({
        'url': server,
        'token': token,
        'scheme': 'https',
        'port': 443,
    })
    driver.login()
    return driver


@tool
def mattermost_read_channel(channel_id: str, limit: int = 50) -> str:
    """
    Mattermost 채널의 최근 메시지를 읽습니다.
    
    Args:
        channel_id: Mattermost 채널 ID
        limit: 가져올 메시지 수 (기본값: 50)
    
    Returns:
        채널 메시지 목록
    """
    try:
        driver = get_mattermost_client()
        
        # 채널 정보 가져오기
        channel = driver.channels.get_channel(channel_id)
        
        # 채널 메시지 가져오기
        posts = driver.posts.get_posts_for_channel(channel_id, params={'per_page': limit})
        
        if not posts.get('posts'):
            return f"📭 Mattermost 채널 {channel['display_name']}에 메시지가 없습니다."
        
        messages = []
        for post_id in posts['order'][:20]:
            post = posts['posts'][post_id]
            user_id = post.get('user_id')
            
            # 사용자 정보 가져오기
            try:
                user = driver.users.get_user(user_id)
                author = user.get('username', 'Unknown')
            except:
                author = 'Unknown'
            
            messages.append(f"• [{author}]: {post['message'][:100]}")
        
        message_summary = "\n".join(messages)
        return f"💬 Mattermost 채널 '{channel['display_name']}' 메시지 ({len(posts['order'])}개):\n\n{message_summary}"
        
    except Exception as e:
        return f"❌ Mattermost 채널 읽기 실패: {str(e)}"


@tool
def mattermost_send_message(channel_id: str, message: str) -> str:
    """
    Mattermost 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Mattermost 채널 ID
        message: 전송할 메시지 내용
    
    Returns:
        전송 결과
    """
    try:
        driver = get_mattermost_client()
        
        # 채널 정보 가져오기
        channel = driver.channels.get_channel(channel_id)
        
        # 메시지 전송
        post = driver.posts.create_post({
            'channel_id': channel_id,
            'message': message
        })
        
        return f"✅ Mattermost 메시지 전송 완료 (채널: {channel['display_name']}, ID: {post['id']})"
        
    except Exception as e:
        return f"❌ Mattermost 메시지 전송 실패: {str(e)}"


@tool
def mattermost_list_channels(team_id: Optional[str] = None) -> str:
    """
    Mattermost 팀의 채널 목록을 조회합니다.
    
    Args:
        team_id: 팀 ID (선택사항, 없으면 사용자가 속한 모든 채널)
    
    Returns:
        채널 목록
    """
    try:
        driver = get_mattermost_client()
        
        # 현재 사용자 정보
        user = driver.users.get_user('me')
        
        if team_id:
            channels = driver.channels.get_channels_for_user(user['id'], team_id)
        else:
            channels = driver.channels.get_channels_for_user(user['id'])
        
        result = f"📁 Mattermost 채널 목록 ({len(channels)}개):\n\n"
        for ch in channels[:20]:
            result += f"• {ch['display_name']} (ID: {ch['id']}, Type: {ch['type']})\n"
        
        return result
        
    except Exception as e:
        return f"❌ Mattermost 채널 목록 조회 실패: {str(e)}"
