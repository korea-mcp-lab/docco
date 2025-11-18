"""
GitHub Tools - config 기반 토큰 관리
"""
from typing import Optional, Any
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from app.models.tokens import TokenSource

try:
    from github import Github, GithubException
    GITHUB_AVAILABLE = True
except ImportError:
    GITHUB_AVAILABLE = False
    Github = Any
    GithubException = Exception


def get_github_client(config: RunnableConfig):
    """config에서 GitHub 토큰을 가져와 클라이언트 생성"""
    if not GITHUB_AVAILABLE:
        raise ValueError("PyGithub 라이브러리가 설치되지 않았습니다.")
    
    api_tokens = config.get("configurable", {}).get("api_tokens", {})
    github_token = api_tokens.get(TokenSource.GITHUB)
    
    if not github_token:
        raise ValueError("GitHub 토큰이 설정되지 않았습니다.")
    
    return Github(github_token)


@tool
def github_create_issue(repo: str, title: str, body: Optional[str], labels: Optional[str], config: RunnableConfig) -> str:
    """GitHub 레포지토리에 이슈를 생성합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo 예: microsoft/vscode)
        title: 이슈 제목
        body: 이슈 내용 (선택 사항)
        labels: 이슈 레이블 (쉼표로 구분된 문자열, 선택 사항)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        생성된 이슈의 URL
    """
    try:
        client = get_github_client(config)
        repository = client.get_repo(repo)
        
        label_list = [label.strip() for label in labels.split(",")] if labels else []
        
        issue = repository.create_issue(title=title, body=body, labels=label_list)
        
        return f"✅ 이슈가 생성되었습니다: {issue.html_url}"
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 이슈 생성 실패: {str(e)}"


@tool
def github_list_issues(repo: str, state: str, labels: Optional[str], config: RunnableConfig) -> str:
    """GitHub 레포지토리의 이슈 목록을 조회합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo)
        state: 이슈 상태 (open, closed, all 중 하나)
        labels: 이슈 레이블 (쉼표로 구분된 문자열, 선택 사항)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        이슈 목록
    """
    try:
        client = get_github_client(config)
        repository = client.get_repo(repo)
        
        label_list = [label.strip() for label in labels.split(",")] if labels else []
        
        issues = repository.get_issues(state=state, labels=label_list)
        
        if issues.totalCount == 0:
            return "🔍 조회된 이슈가 없습니다."
        
        issue_list = []
        for issue in issues[:30]:
            issue_list.append(f"#{issue.number} - {issue.title} ({issue.state})")
        
        result = f"📋 {repo} - 이슈 목록 (상태: {state})\n\n" + "\n".join(issue_list)
        
        return result
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 이슈 목록 조회 실패: {str(e)}"


@tool
def github_get_repo_info(repo: str, config: RunnableConfig) -> str:
    """GitHub 레포지토리의 정보를 조회합니다.
    
    Args:
        repo: 레포지토리 이름 (형식: owner/repo)
        config: RunnableConfig (api_tokens 포함)
    
    Returns:
        레포지토리 정보
    """
    try:
        client = get_github_client(config)
        repository = client.get_repo(repo)
        
        info = f"""📦 GitHub 레포지토리: {repository.full_name}

⭐ Stars: {repository.stargazers_count}
🍴 Forks: {repository.forks_count}
👀 Watchers: {repository.watchers_count}
📝 Description: {repository.description or '설명 없음'}
🔗 URL: {repository.html_url}
📅 생성일: {repository.created_at}
🔄 마지막 업데이트: {repository.updated_at}
"""
        
        return info
        
    except ValueError as e:
        return f"❌ {str(e)}"
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 레포지토리 정보 조회 실패: {str(e)}"
