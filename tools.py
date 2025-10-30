import os
from langchain_core.tools import tool
from dotenv import load_dotenv

from notion_client import Client
from github import Github

load_dotenv()

# --- Notion Tools ---
@tool
def search_notion(query: str) -> str:
    """
    Notion 워크스페이스에서 특정 키워드를 포함하는 페이지나 데이터베이스를 검색합니다.
    회의록, 프로젝트 문서, 기획안 등을 찾을 때 유용합니다.
    """
    print(f"--- Notion 검색 실행: {query} ---")
    # 실제 Notion API 연동 로직
    client = Client(auth=os.environ["NOTION_API_KEY"])
    results = client.search(query=query)
    return f"'{query}'에 대한 Notion 검색 결과: {results}"

@tool
def get_github_issue_details(repo: str, issue_number: int) -> str:
    """
    특정 GitHub 저장소(repository)에서 주어진 번호의 이슈 상세 정보를 가져옵니다.
    'repo'는 '소유자/저장소이름' 형식입니다 (예: 'myorg/myproject').
    """
    print(f"--- GitHub 이슈 조회: {repo} #{issue_number} ---")
    
    # ✨ 1. try...except 블록으로 API 호출 코드를 감쌉니다.
    try:
        g = Github(os.environ["GITHUB_API_TOKEN"])
        repo_obj = g.get_repo(repo)
        issue = repo_obj.get_issue(number=issue_number)
        
        assignee = "없음"
        if issue.assignee:
            assignee = issue.assignee.login
            
        return f"'{repo} #{issue_number}' 이슈 정보: [상태] {issue.state}, [담당자] {assignee}, [내용] {issue.body}"

    # ✨ 2. GitHub API 오류가 발생하면 이 블록이 실행됩니다.
    except UnknownObjectException:
        # 존재하지 않는 리소스(404 Not Found) 오류 처리
        return f"오류: GitHub에서 '{repo}' 저장소 또는 #{issue_number} 이슈를 찾을 수 없습니다. 이름과 번호를 다시 확인해주세요."
    except Exception as e:
        # 그 외 다른 모든 예외 처리 (인증 오류, 권한 오류 등)
        return f"오류: GitHub API와 통신하는 중 문제가 발생했습니다: {e}"


all_tools = [search_notion, get_github_issue_details]