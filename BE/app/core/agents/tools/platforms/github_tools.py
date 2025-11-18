"""
GitHub Tools - GitHub API를 활용한 이슈 및 PR 관리
"""
from typing import Optional
from github import Github, GithubException, Auth
from langchain_core.tools import tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import crud_token
from app.db.session import get_db_session
from app.models.tokens import TokenSource
from app.utils.encryption import decrypt_value


async def get_github_client(team_id: int, db: AsyncSession) -> Github:
    """
    DB에서 팀의 GitHub 토큰을 조회하여 Github 클라이언트 객체를 반환합니다.
    """
    # decrypt=True(기본값)를 통해 복호화된 토큰을 가져옵니다.
    token_record = await crud_token.get_token_by_team_and_source(
        db=db, team_id=team_id, source=TokenSource.GITHUB
    )

    if not token_record or not token_record.api_token:
        raise ValueError(f"❌ 팀(ID: {team_id})에 GitHub 연동 토큰이 설정되지 않았습니다.")

    # 최신 PyGithub 권장 방식 (Auth 객체 사용)
    auth = Auth.Token(decrypt_value(token_record.api_token))
    return Github(auth=auth)

@tool
async def github_create_issue(team_id: int, repo: str, title: str, body: Optional[str] = None, labels: Optional[str] = None) -> str:
    """GitHub 레포지토리에 이슈를 생성합니다."""
    try:
        async with get_db_session() as db:
            client = await get_github_client(team_id, db)
            repo = client.get_repo(repo)

            label_list = [label.strip() for label in labels.split(",")] if labels else []
            issue = repo.create_issue(title=title, body=body, labels=label_list)

            return f"✅ 이슈가 생성되었습니다: {issue.html_url}"

    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"

    except Exception as e:
        return f"❌ 이슈 생성 실패: {str(e)}"


@tool
async def github_list_issues(team_id: int, repo: str, state: str = "open", labels: Optional[str] = None) -> str:
    """GitHub 레포지토리의 이슈 목록을 조회합니다."""
    try:
        async with get_db_session() as db:
            client = await get_github_client(team_id, db)
            repo = client.get_repo(repo)

            label_list = [label.strip() for label in labels.split(",")] if labels else []
            issues = repo.get_issues(state=state, labels=label_list)

            if issues.totalCount == 0:
                return "🔍 조회된 이슈가 없습니다."

            issue_list = [
                f"#{issue.number} - {issue.title} ({issue.state})"
                for issue in issues[:30]
            ]

            result = f"📋 {repo.full_name} - 이슈 목록 (상태: {state})\n\n" + "\n".join(issue_list)

            if issues.totalCount > 30:
                result += f"\n\n... 외 {issues.totalCount - 30}개 이슈"

            return result

    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"

    except Exception as e:
        return f"❌ 이슈 목록 조회 실패: {str(e)}"


@tool
async def github_get_repo_info(team_id: int, repo: str) -> str:
    """GitHub 레포지토리 정보를 조회합니다."""
    try:
        async with get_db_session() as db:
            client = await get_github_client(team_id, db)
            repo = client.get_repo(repo)

            info = f"""📦 GitHub 레포지토리: {repo.full_name}

📝 설명: {repo.description or 'N/A'}
⭐ Stars: {repo.stargazers_count:,}
🍴 Forks: {repo.forks_count:,}
👁️ Watchers: {repo.watchers_count:,}
📂 언어: {repo.language or 'N/A'}
📅 생성일: {repo.created_at.strftime('%Y-%m-%d')}
🔄 마지막 업데이트: {repo.updated_at.strftime('%Y-%m-%d')}
🔗 URL: {repo.html_url}
"""
            return info

    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"

    except Exception as e:
        return f"❌ GitHub 레포지토리 정보 조회 실패: {str(e)}"