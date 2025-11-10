"""
Mattermost Tools - Mattermost REST API를 활용한 채널 데이터 읽기 및 메시지 전송
"""
import os
from typing import Optional, List, Dict, Any
import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()


def get_mattermost_config() -> tuple[str, str]:
    """Mattermost 설정 정보 반환"""
    api_url = os.getenv("MATTERMOST_API_URL")
    token = os.getenv("MATTERMOST_BOT_TOKEN") or os.getenv("MATTERMOST_TOKEN")
    
    # API_URL이 없으면 기본 URL 구성
    if not api_url:
        base_url = os.getenv("MATTERMOST_URL")
        if base_url:
            # URL 정규화
            base_url = base_url.rstrip('/')
            api_url = f"{base_url}/api/v4"
        else:
            raise ValueError("MATTERMOST_URL 또는 MATTERMOST_API_URL이 설정되지 않았습니다.")
    
    if not token:
        raise ValueError("MATTERMOST_BOT_TOKEN 또는 MATTERMOST_TOKEN이 설정되지 않았습니다.")
    
    return api_url, token


def get_http_client() -> httpx.Client:
    """동기 HTTP 클라이언트 생성"""
    api_url, token = get_mattermost_config()
    
    return httpx.Client(
        base_url=api_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        },
        timeout=30.0,
        verify=True
    )


def get_channel_info(client: httpx.Client, channel_identifier: str) -> tuple[Optional[dict], str]:
    """
    채널 정보를 가져옵니다. ID 또는 이름(name)으로 조회를 시도합니다.
    
    Returns:
        (channel_dict, error_message) 튜플
    """
    # 먼저 채널 ID로 시도
    try:
        response = client.get(f"/channels/{channel_identifier}")
        response.raise_for_status()
        return response.json(), ""
    except httpx.HTTPStatusError as e:
        if e.response.status_code != 400:
            return None, f"{e.response.status_code} - {e.response.text}"
    
    # 채널 ID로 실패하면, 팀별로 채널 이름으로 조회 시도
    try:
        # 현재 사용자의 팀 목록 가져오기
        user_response = client.get("/users/me")
        user_response.raise_for_status()
        user = user_response.json()
        user_id = user.get('id')
        
        teams_response = client.get(f"/users/{user_id}/teams")
        teams_response.raise_for_status()
        teams = teams_response.json()
        
        # 각 팀에서 채널 이름으로 조회
        for team in teams:
            team_id = team.get('id')
            try:
                response = client.get(f"/teams/{team_id}/channels/name/{channel_identifier}")
                response.raise_for_status()
                return response.json(), ""
            except httpx.HTTPStatusError:
                continue
        
        return None, f"채널을 찾을 수 없습니다. (ID 또는 이름: {channel_identifier})"
    
    except Exception as e:
        return None, f"채널 조회 중 오류 발생: {str(e)}"


@tool
def mattermost_read_channel(channel_id: str, limit: int = 50) -> str:
    """
    Mattermost 채널의 최근 메시지를 읽습니다.
    
    Args:
        channel_id: Mattermost 채널 ID 또는 채널 이름 (예: d9ca5af507cfff4dea09feacab531908)
        limit: 가져올 메시지 수 (기본값: 50)
    
    Returns:
        채널 메시지 목록
    """
    try:
        with get_http_client() as client:
            # 채널 정보 가져오기 (ID 또는 이름으로)
            channel, error = get_channel_info(client, channel_id)
            if not channel:
                return f"❌ 채널 정보 조회 실패: {error}"
            
            channel_name = channel.get('display_name', 'Unknown')
            actual_channel_id = channel.get('id')
            
            # 채널 메시지 가져오기 (페이지네이션)
            all_posts = []
            page = 0
            per_page = min(limit, 60)
            
            try:
                while len(all_posts) < limit:
                    params = {"page": page, "per_page": per_page}
                    response = client.get(f"/channels/{actual_channel_id}/posts", params=params)
                    response.raise_for_status()
                    
                    data = response.json()
                    post_map = data.get("posts", {})
                    post_order = data.get("order", [])
                    
                    if not post_order:
                        break
                    
                    page_posts = [post_map[post_id] for post_id in post_order if post_id in post_map]
                    all_posts.extend(page_posts)
                    
                    if len(post_order) < per_page:
                        break
                    
                    page += 1
                    
            except httpx.HTTPStatusError as e:
                return f"❌ 채널 메시지 조회 실패: {e.response.status_code} - {e.response.text}"
            except Exception as e:
                return f"❌ 채널 메시지 조회 실패: {str(e)}"
            
            if not all_posts:
                return f"📭 Mattermost 채널 '{channel_name}'에 메시지가 없습니다."
            
            # 시간순 정렬 (oldest first)
            all_posts.reverse()
            
            messages = []
            post_count = 0
            
            # 사용자 정보 캐시
            user_cache = {}
            
            for post in all_posts:
                # 시스템 메시지 제외
                if post.get('type', '').startswith('system_'):
                    continue
                
                message_text = post.get('message', '').strip()
                if not message_text:
                    continue
                
                user_id = post.get('user_id')
                
                # 사용자 정보 가져오기 (캐시 사용)
                if user_id not in user_cache:
                    try:
                        user_response = client.get(f"/users/{user_id}")
                        user_response.raise_for_status()
                        user = user_response.json()
                        user_cache[user_id] = user.get('username', 'Unknown')
                    except:
                        user_cache[user_id] = 'Unknown'
                
                author = user_cache[user_id]
                
                # 메시지 길이 제한
                display_message = message_text[:200] + '...' if len(message_text) > 200 else message_text
                messages.append(f"• [{author}]: {display_message}")
                post_count += 1
                
                if post_count >= 20:
                    break
            
            if not messages:
                return f"📭 Mattermost 채널 '{channel_name}'에 일반 메시지가 없습니다."
            
            message_summary = "\n".join(messages)
            return f"💬 Mattermost 채널 '{channel_name}' 메시지 (전체: {len(all_posts)}개, 표시: {post_count}개):\n\n{message_summary}"
        
    except Exception as e:
        return f"❌ Mattermost 채널 읽기 실패: {str(e)}"


@tool
def mattermost_send_message(channel_id: str, message: str) -> str:
    """
    Mattermost 채널에 메시지를 전송합니다.
    
    Args:
        channel_id: Mattermost 채널 ID 또는 채널 이름
        message: 전송할 메시지 내용
    
    Returns:
        전송 결과
    """
    try:
        with get_http_client() as client:
            # 채널 정보 가져오기 (ID 또는 이름으로)
            channel, error = get_channel_info(client, channel_id)
            if not channel:
                return f"❌ 채널 정보 조회 실패: {error}"
            
            channel_name = channel.get('display_name', 'Unknown')
            actual_channel_id = channel.get('id')
            
            # 메시지 전송
            try:
                payload = {
                    'channel_id': actual_channel_id,
                    'message': message
                }
                response = client.post("/posts", json=payload)
                response.raise_for_status()
                post = response.json()
                post_id = post.get('id', 'Unknown')
                return f"✅ Mattermost 메시지 전송 완료\n채널: {channel_name}\n메시지 ID: {post_id}"
            except httpx.HTTPStatusError as e:
                return f"❌ 메시지 전송 실패 (채널: {channel_name}): {e.response.status_code} - {e.response.text}"
        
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
        with get_http_client() as client:
            # 현재 사용자 정보
            try:
                response = client.get("/users/me")
                response.raise_for_status()
                user = response.json()
                user_id = user.get('id')
            except httpx.HTTPStatusError as e:
                return f"❌ 사용자 정보 조회 실패: {e.response.status_code}"
            
            # 채널 목록 가져오기
            try:
                if team_id:
                    response = client.get(f"/users/{user_id}/teams/{team_id}/channels")
                else:
                    response = client.get(f"/users/{user_id}/channels")
                response.raise_for_status()
                channels = response.json()
            except httpx.HTTPStatusError as e:
                return f"❌ 채널 목록 조회 실패: {e.response.status_code}"
            
            if not channels:
                return "📁 접근 가능한 Mattermost 채널이 없습니다."
            
            result = f"📁 Mattermost 채널 목록 (총 {len(channels)}개):\n\n"
            for idx, ch in enumerate(channels[:20], 1):
                ch_name = ch.get('display_name', 'Unknown')
                ch_id = ch.get('id', 'Unknown')
                ch_type = ch.get('type', 'Unknown')
                result += f"{idx}. {ch_name}\n   ID: {ch_id}\n   Type: {ch_type}\n\n"
            
            if len(channels) > 20:
                result += f"... 외 {len(channels) - 20}개 채널\n"
            
            return result
        
    except Exception as e:
        return f"❌ Mattermost 채널 목록 조회 실패: {str(e)}"
