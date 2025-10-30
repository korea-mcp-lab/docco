import os
from typing import List
from dotenv import load_dotenv
from fastmcp import FastMCP
from github import Github
from github.GithubException import UnknownObjectException

load_dotenv()
mcp = FastMCP("GitHub MCP Server")

def _get_github():
    token = os.getenv("GITHUB_API_TOKEN")
    # Allow anonymous usage for fewer setup steps (rate-limited by GitHub).
    return Github(token) if token else Github()

# ✅ 코어 함수 정의 (데코레이터 없이)
def _github_readme_impl(repo_full_name: str) -> dict:
    """해당 저장소의 기본 README 내용을 텍스트로 반환 (구현부)"""
    try:
        g = _get_github()
        repo = g.get_repo(repo_full_name)
        readme = repo.get_readme()
        content = readme.decoded_content.decode("utf-8", errors="replace")
        return {"repo": repo_full_name, "readme": content}
    except UnknownObjectException:
        return {"error": f"'{repo_full_name}' 저장소 또는 README를 찾을 수 없습니다."}
    except Exception as e:
        return {"error": f"GitHub API 통신 문제: {e}"}

def _github_list_paths_impl(repo_full_name: str, path: str = "") -> dict:
    """주어진 경로(디렉토리)의 파일/폴더 목록을 반환 (구현부)"""
    try:
        g = _get_github()
        repo = g.get_repo(repo_full_name)
        items = repo.get_contents(path or "")
        if not isinstance(items, list):
            return {"repo": repo_full_name, "path": items.path, "type": items.type}
        entries = [{"type": it.type, "path": it.path} for it in items]
        return {"repo": repo_full_name, "path": path or "", "items": entries}
    except UnknownObjectException:
        return {"error": f"'{repo_full_name}' 또는 경로 '{path}' 를 찾을 수 없습니다."}
    except Exception as e:
        return {"error": f"GitHub API 통신 문제: {e}"}

def _github_get_file_impl(repo_full_name: str, path: str) -> dict:
    """파일 내용을 반환 (구현부)"""
    try:
        g = _get_github()
        repo = g.get_repo(repo_full_name)
        file_or_dir = repo.get_contents(path)
        if isinstance(file_or_dir, list):
            entries = [{"type": it.type, "path": it.path} for it in file_or_dir]
            return {"repo": repo_full_name, "path": path, "is_directory": True, "items": entries}
        content = file_or_dir.decoded_content.decode("utf-8", errors="replace")
        return {"repo": repo_full_name, "path": path, "is_directory": False, "content": content}
    except UnknownObjectException:
        return {"error": f"'{repo_full_name}' 또는 파일 '{path}' 를 찾을 수 없습니다."}
    except Exception as e:
        return {"error": f"GitHub API 통신 문제: {e}"}

# ✅ FastMCP 도구로 등록
@mcp.tool
def github_readme(repo_full_name: str) -> dict:
    """해당 저장소의 기본 README 내용을 텍스트로 반환합니다. 예: 'owner/repo'"""
    return _github_readme_impl(repo_full_name)

@mcp.tool
def github_list_paths(repo_full_name: str, path: str = "") -> dict:
    """주어진 경로(디렉토리)의 파일/폴더 목록을 반환합니다. path가 비면 루트."""
    return _github_list_paths_impl(repo_full_name, path)

@mcp.tool
def github_get_file(repo_full_name: str, path: str) -> dict:
    """파일 내용을 반환합니다. path 예: 'src/main.py'"""
    return _github_get_file_impl(repo_full_name, path)

if __name__ == "__main__":
    mcp.run()
