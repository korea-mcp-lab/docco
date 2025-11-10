"""
GitHub Tools - GitHub API를 활용한 이슈 및 PR 관리
"""
import os
from typing import Optional
from github import Github, GithubException
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()


def get_github_client() -> Github:
    """GitHub 클라이언트 초기화"""
    token = os.getenv("GITHUB_API_TOKEN")  # 환경변수 이름 수정
    if not token:
        raise ValueError("GITHUB_API_TOKEN이 설정되지 않았습니다.")
    return Github(token)


@tool
def github_create_issue(repo: str, title: str, body: Optional[str] = None, labels: Optional[str] = None) -> str:
    """GitHub 레포지토리에 이슈를 생성합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo 예: microsoft/vscode)
        title: 이슈 제목
        body: 이슈 내용 (선택 사항)
        labels: 이슈 레이블 (쉼표로 구분된 문자열, 선택 사항)
    
    Returns:
        생성된 이슈의 URL
    """
    try:
        client = get_github_client()
        repo = client.get_repo(repo)
        
        # 레이블 처리
        label_list = [label.strip() for label in labels.split(",")] if labels else []
        
        # 이슈 생성
        issue = repo.create_issue(title=title, body=body, labels=label_list)
        
        return f"✅ 이슈가 생성되었습니다: {issue.html_url}"
        
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 이슈 생성 실패: {str(e)}"


@tool
def github_list_issues(repo: str, state: str = "open", labels: Optional[str] = None) -> str:
    """GitHub 레포지토리의 이슈 목록을 조회합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo)
        state: 이슈 상태 (open, closed, all 중 하나)
        labels: 이슈 레이블 (쉼표로 구분된 문자열, 선택 사항)
    
    Returns:
        이슈 목록
    """
    try:
        client = get_github_client()
        repo = client.get_repo(repo)
        
        # 레이블 처리
        label_list = [label.strip() for label in labels.split(",")] if labels else []
        
        # 이슈 조회
        issues = repo.get_issues(state=state, labels=label_list)
        
        if issues.totalCount == 0:
            return "🔍 조회된 이슈가 없습니다."
        
        issue_list = []
        for issue in issues[:30]:
            issue_list.append(f"#{issue.number} - {issue.title} ({issue.state})")
        
        result = f"📋 {repo} - 이슈 목록 (상태: {state})\n\n" + "\n".join(issue_list)
        
        if issues.totalCount > 30:
            result += f"\n\n... 외 {issues.totalCount - 30}개 이슈"
        
        return result
        
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 이슈 목록 조회 실패: {str(e)}"


@tool
def github_get_repo_info(repo: str) -> str:
    """GitHub 레포지토리 정보를 조회합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo 예: microsoft/vscode)
    
    Returns:
        레포지토리 정보
    """
    try:
        client = get_github_client()
        repo = client.get_repo(repo)
        
        # 기본 정보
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
