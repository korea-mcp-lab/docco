import os
import httpx
import asyncio
from datetime import datetime, timezone

# --- 환경 변수 설정 ---
MATTERMOST_API_URL = os.getenv(
    "MATTERMOST_API_URL",
    "https://k13a404.p.ssafy.io/mattermost/api/v4"
)
MATTERMOST_BOT_TOKEN = os.getenv(
    "MATTERMOST_BOT_TOKEN"
)


class MattermostClient:
    """
    Mattermost API와 비동기 통신을 위한 클라이언트입니다.
    """

    def __init__(self, base_url: str, token: str):
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=self.headers,
            timeout=10.0
        )

    async def close(self):
        """클라이언트를 닫습니다."""
        await self.client.aclose()

    async def get_all_channel_posts(self, channel_id: str, page_size: int = 60):
        """
        (posts.yaml: GET /api/v4/channels/{channel_id}/posts)
        페이지네이션을 통해 채널의 '모든' 게시물을 가져옵니다.
        """
        if not channel_id:
            raise ValueError("channel_id가 필요합니다.")

        all_posts_list = []
        current_page = 0

        while True:
            params = {
                "page": current_page,
                "per_page": page_size
            }

            try:
                print(f"  - {current_page} 페이지 로드 중...")
                # API: /channels/{channel_id}/posts
                # 'page'와 'per_page' 파라미터를 사용하여 페이지네이션을 구현합니다.
                response = await self.client.get(f"/channels/{channel_id}/posts", params=params)
                response.raise_for_status()

                data = response.json()

                post_map = data.get("posts", {})
                post_order = data.get("order", [])

                # 'order'가 비어있으면, 더 이상 가져올 게시물이 없다는 의미입니다.
                if not post_order:
                    print("  - 모든 페이지 로드 완료.")
                    break

                # API는 최신순으로 반환하므로, 페이지별로 정렬된 게시물을 리스트에 추가합니다.
                page_posts = [post_map[post_id] for post_id in post_order if post_id in post_map]
                all_posts_list.extend(page_posts)

                # 다음 페이지로 이동
                current_page += 1

            except httpx.HTTPStatusError as e:
                print(f"API 오류 (get_all_channel_posts): {e.response.status_code} - {e.response.text}")
                break
            except httpx.RequestError as e:
                print(f"요청 오류 (get_all_channel_posts): {e}")
                break

        # API는 기본적으로 최신순(newest first)으로 데이터를 반환합니다.
        # AI 요약을 위해 시간순(oldest first)으로 정렬합니다.
        all_posts_list.reverse()
        return all_posts_list


async def main():
    """
    메인 실행 함수 (테스트용)
    """
    # 슬래시 명령어 로그에서 확인한 채널 ID를 여기에 입력합니다.
    TARGET_CHANNEL_ID = "gtxr76kdy3dctbmpfte9ci6r8o"

    print(f"Mattermost 클라이언트 초기화...")
    client = MattermostClient(base_url=MATTERMOST_API_URL, token=MATTERMOST_BOT_TOKEN)

    try:
        print(f"채널 [{TARGET_CHANNEL_ID}]의 모든 대화 내역 가져오기 시작...")

        posts = await client.get_all_channel_posts(TARGET_CHANNEL_ID)

        if not posts:
            print("  [결과] 이 채널에는 게시물이 없습니다.")
            return

        print(f"\n[성공] 총 {len(posts)}개의 게시물을 가져왔습니다.")
        print("--- (AI Agent 요약 대상 채팅 목록) ---")

        for post in posts:
            if post.get("type", "").startswith("system_"):
                continue

            user_id = post.get('user_id')
            message = post.get('message', '')  # 원본 메시지
            create_at_ms = post.get('create_at', 0)
            create_at_dt = datetime.fromtimestamp(create_at_ms / 1000, tz=timezone.utc)

            # [수정된 부분]
            # .splitlines()[0]와 "..."를 제거하여 전체 메시지가 출력되도록 합니다.
            log_line = f"[{create_at_dt.isoformat()}] (User: {user_id}): {message}"

            print(log_line)  # 수정된 로그 라인을 출력

    except Exception as e:
        print(f"예상치 못한 오류 발생: {e}")

    finally:
        await client.close()
        print("\n[완료] 클라이언트 연결을 종료합니다.")


if __name__ == "__main__":
    asyncio.run(main())