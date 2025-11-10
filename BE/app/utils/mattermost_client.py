# BE/app/utils/mattermost_client.py
from typing import Optional, Dict, Any

import httpx
from datetime import datetime, timezone

class MattermostClient:
    """
    Mattermost API와 비동기 통신을 위한 클라이언트입니다.
    """
    def __init__(self, http_client: httpx.AsyncClient, token: str):
        self.http_client = http_client
        self.token = token
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }

    async def get_user_profile(self, mm_user_id: str) -> Optional[
        Dict[str, Any]]:
        """
        [어드민 봇 전용]
        Mattermost 사용자 ID를 이용해 해당 사용자의 전체 프로필
        (이메일 포함)을 조회합니다.
        """
        try:
            response = await self.http_client.get(
                f"/users/{mm_user_id}",
                headers=self.headers
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            print(f"API 오류 (get_user_profile): {e.response.status_code}")
            # 403 Forbidden이면 봇이 어드민 권한이 없는 것입니다.
            return None
        except httpx.RequestError as e:
            print(f"요청 오류 (get_user_profile): {e}")
            return None


    async def get_all_channel_posts(self, channel_id: str, page_size: int = 60):
        """
        페이지네이션을 통해 채널의 '모든' 게시물을 가져옵니다.
        """
        if not channel_id:
            raise ValueError("channel_id가 필요합니다.")

        all_posts_list = []
        current_page = 0

        while True:
            params = {"page": current_page, "per_page": page_size}
            try:
                # 공유 클라이언트를 사용하여 API 호출 (비동기 I/O - Tip #1)
                response = await self.http_client.get(
                    f"/channels/{channel_id}/posts",
                    params=params,
                    headers=self.headers  # 매 요청 시 인증 헤더 전달
                )
                response.raise_for_status()
                data = response.json()

                post_map = data.get("posts", {})
                post_order = data.get("order", [])

                if not post_order:
                    break

                page_posts = [post_map[post_id] for post_id in post_order if post_id in post_map]
                all_posts_list.extend(page_posts)
                current_page += 1

            except httpx.HTTPStatusError as e:
                print(f"API 오류 (get_all_channel_posts): {e.response.status_code}")
                break
            except httpx.RequestError as e:
                print(f"요청 오류 (get_all_channel_posts): {e}")
                break

        all_posts_list.reverse()
        return all_posts_list