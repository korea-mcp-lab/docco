import logging
from typing import Optional
from urllib.parse import urlparse
from github import Github, GithubException, Auth
from langchain_core.tools import tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import crud_token
from app.db.session import AsyncSessionFactory
from app.models.tokens import TokenSource
from app.utils.encryption import decrypt_value
from langchain_core.runnables import RunnableConfig

logger = logging.getLogger(__name__)
# ==========================================
# 1. Helper Functions
# ==========================================

def parse_repo_input(input_str: Optional[str]) -> Optional[str]:
    """
    입력값(URL 또는 문자열)에서 'owner/repo'만 추출합니다.
    """
    if not input_str:
        return None

    # URL인 경우 파싱
    if "github.com" in input_str:
        parsed = urlparse(input_str)
        path = parsed.path.strip("/")
        if path.endswith(".git"):
            path = path[:-4]
        return path

    return input_str.strip()


async def get_github_context(team_id: int, db: AsyncSession):
    """
    GitHub 클라이언트와 팀의 기본 레포지토리 이름을 함께 반환합니다.
    Returns: (client, default_repo_name)
    """
    logger.info(f"[GitHub] Context 요청 - Team ID: {team_id}")  # [로그]

    token_record = await crud_token.get_token_by_team_and_source(
        db=db, team_id=team_id, source=TokenSource.GITHUB
    )

    if not token_record or not token_record.api_token:
        logger.error(f"[GitHub] 토큰 없음 - Team ID: {team_id}")  # [로그]
        raise ValueError(f"❌ 팀(ID: {team_id})에 GitHub 연동 토큰이 설정되지 않았습니다.")

    # 토큰 복호화 및 클라이언트 생성
    api_token = decrypt_value(token_record.api_token)
    auth = Auth.Token(api_token)
    client = Github(auth=auth)

    # [로그] 현재 토큰이 누구 것인지 확인 (API 호출 발생)
    try:
        user = client.get_user()
        logger.info(f"[GitHub] Authenticated User: {user.login}")
    except Exception as e:
        logger.error(f"[GitHub] 사용자 인증 실패: {str(e)}")
        raise ValueError("GitHub 토큰이 유효하지 않거나 만료되었습니다.")

    # 기본 레포지토리 이름 복호화 (project_name 컬럼 사용)
    default_repo = decrypt_value(
        token_record.project_name) if token_record.project_name else None
    logger.info(f"[GitHub] Default Repo from DB: {default_repo}")  # [로그]

    return client, default_repo

# ==========================================
# 2. Tools
# ==========================================

@tool(parse_docstring=True)
async def github_list_repos(config: RunnableConfig) -> str:
    """
    Lists repositories accessible by the current token.

    Use this tool if the default repository is not what the user wants, or to find the correct 'owner/repo' name.

    Returns:
        str: List of repositories formatted as a markdown list.
    """
    print("========== github_list_repos 호출 ==========")

    # 1. Config에서 team_id 추출 (Agent가 주입)
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."

    # 2. DB 연결 및 로직 수행
    async with AsyncSessionFactory() as db:
        try:
            client, _ = await get_github_context(team_id, db)

            # 사용자 정보 조회
            user = client.get_user()

            # 레포지토리 목록 조회 (최근 업데이트순)
            repos = user.get_repos(sort="updated", direction="desc")

            result = f"📦 **Repositories for {user.login} (Top 10 updated):**\n"
            for i, repo in enumerate(repos):
                if i >= 10: break
                result += f"• **{repo.full_name}** ({'🔒 Private' if repo.private else '🌍 Public'})\n"

            return result
        except Exception as e:
            return f"❌ 레포지토리 목록 조회 실패: {str(e)}"


@tool(parse_docstring=True)
async def github_create_issue(
    config: RunnableConfig,
    title: str,
    body: Optional[str] = None,
    repo_name: Optional[str] = None,
    labels: Optional[str] = None
) -> str:
    """
    Creates a new issue in a GitHub repository.

    Args:
        title (str): The title of the issue.
        body (str, optional): The detailed description.
        repo_name (str, optional): Repository name ("owner/repo") or URL.
                                   If not provided, uses the team's default repository from DB.
        labels (str, optional): Comma-separated labels (e.g., "bug, help wanted").

    Returns:
        str: Success message with URL.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            logger.info(
                f"[GitHub] Create Issue 요청 - Title: {title}, Repo Input: {repo_name}")  # [로그]

            client, default_repo = await get_github_context(team_id, db)

            # 1. 레포지토리 결정 (입력값 우선 -> 없으면 DB 기본값)
            target_repo_str = parse_repo_input(repo_name) or default_repo
            logger.info(f"[GitHub] Target Repo: {target_repo_str}")  # [로그]

            if not target_repo_str:
                return "❌ 레포지토리가 지정되지 않았고, 기본 설정도 없습니다. `github_list_repos`로 목록을 확인하세요."

            # 2. 레포지토리 접근 확인 (여기서 404가 자주 발생함)
            try:
                repo = client.get_repo(target_repo_str)
                logger.info(
                    f"[GitHub] Repo Access OK - {repo.full_name} (Private: {repo.private})")  # [로그]
            except GithubException as e:
                if e.status == 404:
                    user = client.get_user()
                    error_detail = (
                        f"❌ [404 Not Found] 레포지토리 '{target_repo_str}'에 접근할 수 없습니다.\n"
                        f"현재 토큰 사용자: {user.login}\n"
                        f"가능한 원인:\n"
                        f"1. 토큰에 'repo' 스코프가 없습니다.\n"
                        f"2. Organization SSO 승인(Authorize)이 누락되었습니다.\n"
                        f"3. 사용자가 해당 레포의 멤버가 아닙니다."
                    )
                    logger.error(f"[GitHub API Error] {error_detail}")
                    return error_detail
                raise e

            # 3. 라벨 처리
            label_list = [l.strip() for l in
                          labels.split(",")] if labels else []
            if label_list:
                logger.info(f"[GitHub] Labels: {label_list}")

            # 4. 이슈 생성
            issue = repo.create_issue(title=title, body=body, labels=label_list)
            logger.info(f"[GitHub] Issue Created: {issue.html_url}")  # [로그]

            return (
                f"✅ **Issue Created Successfully!**\n"
                f"• Repository: {target_repo_str}\n"
                f"• Issue: #{issue.number} {issue.title}\n"
                f"• URL: {issue.html_url}"
            )

        except GithubException as e:
            logger.error(f"[GitHub API Error] {e.data}")
            return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"[GitHub Error] {str(e)}", exc_info=True)
            return f"❌ 이슈 생성 실패: {str(e)}"


@tool(parse_docstring=True)
async def github_list_issues(
    config: RunnableConfig,
    repo_name: Optional[str] = None,
    state: str = "open",
    labels: Optional[str] = None,
    limit: int = 10
) -> str:
    """
    Lists issues in a GitHub repository.

    Args:
        repo_name (str, optional): Repository name ("owner/repo"). If not provided, uses the team's default repository from DB.
        state (str, optional): Issue state - "open", "closed", or "all" (Default: "open").
        labels (str, optional): Filter by labels (comma-separated).
        limit (int, optional): Max results (Default: 10).

    Returns:
        str: List of issues.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            logger.info(
                f"[GitHub] List Issues 요청 - Repo: {repo_name}, State: {state}, Labels: {labels}")  # [로그]

            client, default_repo = await get_github_context(team_id, db)

            target_repo_str = parse_repo_input(repo_name) or default_repo

            if not target_repo_str:
                return "❌ 레포지토리가 지정되지 않았고, 기본 설정도 없습니다. `github_list_repos`로 목록을 확인하세요."

            logger.info(f"[GitHub] Target Repo: {target_repo_str}")  # [로그]

            # 2. 레포지토리 접근 및 이슈 조회
            try:
                repo = client.get_repo(target_repo_str)

                label_list = [l.strip() for l in
                              labels.split(",")] if labels else []

                # PyGithub get_issues
                issues = repo.get_issues(state=state, labels=label_list)

                total_count = issues.totalCount  # API 호출 발생
                logger.info(f"[GitHub] Found {total_count} issues")  # [로그]

                if total_count == 0:
                    return f"🔍 '{target_repo_str}'에 조회된 이슈가 없습니다."

                result = f"📋 **{target_repo_str} - Issues ({state})**:\n\n"

                count = 0
                for issue in issues:
                    if count >= limit:
                        break
                    result += f"• [#{issue.number}] {issue.title} ({issue.state})\n"
                    count += 1

                return result

            except GithubException as e:
                if e.status == 404:
                    return f"❌ [404 Not Found] 레포지토리 '{target_repo_str}'를 찾을 수 없거나 접근 권한이 없습니다. (토큰 스코프 및 SSO 승인 확인 필요)"
                raise e

        except GithubException as e:
            logger.error(f"[GitHub API Error] {e.data}")
            return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"[GitHub Error] {str(e)}", exc_info=True)
            return f"❌ 이슈 목록 조회 실패: {str(e)}"


from langchain_core.runnables import RunnableConfig  # [필수 import]


@tool(parse_docstring=True)
async def github_get_issue_details(
    issue_number: int,
    config: RunnableConfig,
    repo_name: Optional[str] = None
) -> str:
    """
    Retrieves full details of a specific issue, including body and comments.

    Args:
        issue_number (int): The issue number (e.g., 42).
        repo_name (str, optional): Repository name ("owner/repo"). If not provided, uses the team's default repository from DB.

    Returns:
        str: Detailed issue info including title, status, author, body, and recent comments.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            logger.info(
                f"[GitHub] Issue Detail 요청 - Number: {issue_number}, Repo: {repo_name}")  # [로그]

            client, default_repo = await get_github_context(team_id, db)

            target_repo_str = parse_repo_input(repo_name) or default_repo

            if not target_repo_str:
                return "❌ 레포지토리가 지정되지 않았고, 기본 설정도 없습니다. `github_list_repos`로 목록을 확인하세요."

            logger.info(f"[GitHub] Target Repo: {target_repo_str}")  # [로그]

            # 2. 이슈 조회
            try:
                repo = client.get_repo(target_repo_str)
                issue = repo.get_issue(number=issue_number)
            except GithubException as e:
                if e.status == 404:
                    return f"❌ [404 Not Found] 이슈 #{issue_number}를 찾을 수 없거나, 레포지토리 '{target_repo_str}'에 접근할 권한이 없습니다."
                raise e

            # 3. 결과 포맷팅
            result = (
                f"📄 **GitHub Issue #{issue.number}**\n"
                f"• **Title**: {issue.title}\n"
                f"• **Repo**: {target_repo_str}\n"
                f"• **State**: {issue.state}\n"
                f"• **Author**: {issue.user.login}\n"
                f"• **URL**: {issue.html_url}\n\n"
                f"📝 **Body**:\n{issue.body[:1000] if issue.body else '(No description)'}...\n"
            )

            # 4. 댓글 조회
            comments = issue.get_comments()
            if comments.totalCount > 0:
                result += f"\n💬 **Recent Comments (Last 5):**\n"
                recent_comments = list(comments.reversed[:5])
                for c in reversed(recent_comments):
                    result += f"- [**{c.user.login}**]: {c.body[:200]}\n"
            else:
                result += "\n💬 **Comments**: None\n"

            return result

        except GithubException as e:
            logger.error(f"[GitHub API Error] {e.data}")
            return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"[GitHub Error] {str(e)}", exc_info=True)
            return f"❌ 이슈 상세 조회 실패: {str(e)}"


@tool(parse_docstring=True)
async def github_get_repo_info(
    config: RunnableConfig,
    repo_name: Optional[str] = None
) -> str:
    """
    Retrieves detailed information about a specific GitHub repository, such as stars, forks, and description.

    Args:
        repo_name (str, optional): The specific repository to query. Accepts 'owner/repo' format or a full GitHub URL. If omitted, the tool uses the team's default repository from the database.

    Returns:
        str: A formatted summary of the repository including name, description, star count, fork count, and language.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")

    if not team_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            logger.info(
                f"[GitHub] Repo Info 요청 - Repo Input: {repo_name}")  # [로그]

            client, default_repo = await get_github_context(team_id, db)

            target_repo_str = parse_repo_input(repo_name) or default_repo

            if not target_repo_str:
                return "❌ 레포지토리가 지정되지 않았고, 기본 설정도 없습니다. `github_list_repos`로 목록을 확인하세요."

            logger.info(f"[GitHub] Target Repo: {target_repo_str}")  # [로그]

            # 2. 레포지토리 정보 조회
            try:
                repo = client.get_repo(target_repo_str)

                info = f"""📦 **GitHub Repository Info**
• Name: {repo.full_name}
• Desc: {repo.description or 'N/A'}
• ⭐ Stars: {repo.stargazers_count:,}
• 🍴 Forks: {repo.forks_count:,}
• 📂 Language: {repo.language or 'N/A'}
• 🔗 URL: {repo.html_url}
"""
                return info

            except GithubException as e:
                if e.status == 404:
                    return f"❌ [404 Not Found] 레포지토리 '{target_repo_str}'를 찾을 수 없거나 접근 권한이 없습니다."
                raise e

        except GithubException as e:
            logger.error(f"[GitHub API Error] {e.data}")
            return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"[GitHub Error] {str(e)}", exc_info=True)
            return f"❌ 레포지토리 정보 조회 실패: {str(e)}"