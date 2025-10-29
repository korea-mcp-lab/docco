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

# --- GitHub Tools ---
@tool
def get_github_issue_details(repo: str, issue_number: int) -> str:
    """
    특정 GitHub 저장소(repository)에서 주어진 번호의 이슈 상세 정보를 가져옵니다.
    'repo'는 '소유자/저장소이름' 형식입니다 (예: 'myorg/myproject').
    """
    
    # 실제 GitHub API 연동 로직
    g = Github(os.environ["GITHUB_API_TOKEN"])
    repo_obj = g.get_repo(repo)
    issue = repo_obj.get_issue(number=issue_number)
    return f"'{repo} #{issue_number}' 이슈 정보: [상태] {issue.state}, [담당자] {issue.assignee}, [내용] {issue.body}"

all_tools = [search_notion, get_github_issue_details]