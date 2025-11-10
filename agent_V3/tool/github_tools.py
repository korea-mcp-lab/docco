"""
GitHub Tools - GitHub SDK를 활용한 레포지토리 읽기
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
def read_github_repository(repo_name: str, include_readme: bool = True) -> str:
    """GitHub 레포지토리의 정보를 읽습니다.
    
    Args:
        repo_name: 레포지토리 이름 (형식: owner/repo 예: microsoft/vscode)
        include_readme: README 내용 포함 여부 (기본값: True)
    
    Returns:
        레포지토리 정보
    """
    try:
        client = get_github_client()
        repo = client.get_repo(repo_name)
        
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
        
        # 최근 커밋
        try:
            commits = repo.get_commits()[:5]
            info += "\n🔖 최근 커밋:\n"
            for commit in commits:
                info += f"  • {commit.commit.message.split(chr(10))[0][:60]} ({commit.commit.author.name})\n"
        except:
            pass
        
        # README 내용
        if include_readme:
            try:
                readme = repo.get_readme()
                readme_content = readme.decoded_content.decode('utf-8')
                info += f"\n📄 README (처음 500자):\n{readme_content[:500]}...\n"
            except:
                info += "\n📄 README: 없음\n"
        
        return info
        
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ GitHub 레포지토리 읽기 실패: {str(e)}"


@tool
def list_github_repo_files(repo_name: str, path: str = "") -> str:
    """GitHub 레포지토리의 파일 목록을 조회합니다.
    
    Args:
        repo_name: 레포지토리 이름 (형식: owner/repo)
        path: 조회할 경로 (기본값: 루트)
    
    Returns:
        파일 및 디렉토리 목록
    """
    try:
        client = get_github_client()
        repo = client.get_repo(repo_name)
        
        contents = repo.get_contents(path)
        
        if not isinstance(contents, list):
            contents = [contents]
        
        file_list = []
        for content in contents[:30]:
            icon = "📁" if content.type == "dir" else "📄"
            size = f"({content.size:,} bytes)" if content.type == "file" else ""
            file_list.append(f"{icon} {content.name} {size}")
        
        result = f"📂 {repo_name}/{path}\n\n" + "\n".join(file_list)
        
        if len(contents) > 30:
            result += f"\n\n... 외 {len(contents) - 30}개 항목"
        
        return result
        
    except GithubException as e:
        return f"❌ GitHub API 오류: {e.data.get('message', str(e))}"
    except Exception as e:
        return f"❌ 파일 목록 조회 실패: {str(e)}"
