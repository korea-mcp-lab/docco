"""
Jira Tools - Jira API를 활용한 티켓 생성
"""
import os
from typing import Optional
from jira import JIRA
from jira.exceptions import JIRAError
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()


def get_jira_client() -> JIRA:
    """Jira 클라이언트 초기화"""
    server = os.getenv("JIRA_SERVER")
    email = os.getenv("JIRA_EMAIL")
    api_token = os.getenv("JIRA_API_TOKEN")
    
    if not all([server, email, api_token]):
        raise ValueError("Jira 환경 변수가 설정되지 않았습니다. JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN을 확인하세요.")
    
    try:
        # Basic Auth 사용 (email + API token)
        jira = JIRA(
            server=server,
            basic_auth=(email, api_token)
        )
        return jira
    except Exception as e:
        raise ValueError(f"Jira 클라이언트 초기화 실패: {str(e)}")


@tool
def create_jira_ticket(
    project_key: str,
    summary: str,
    description: str,
    issue_type: str = "Task"
) -> str:
    """Jira 프로젝트에 새로운 티켓을 생성합니다.
    
    Args:
        project_key: Jira 프로젝트 키 (예: PROJ, TEAM)
        summary: 티켓 제목
        description: 티켓 상세 설명
        issue_type: 이슈 타입 (Task, Bug, Story, Epic 등, 기본값: Task)
    
    Returns:
        생성된 티켓 정보
    """
    try:
        jira = get_jira_client()
        
        # 티켓 생성
        issue_dict = {
            'project': {'key': project_key},
            'summary': summary,
            'description': description,
            'issuetype': {'name': issue_type},
        }
        
        new_issue = jira.create_issue(fields=issue_dict)
        
        # 결과 반환
        server = os.getenv("JIRA_SERVER", "")
        issue_url = f"{server}/browse/{new_issue.key}"
        
        return f"""✅ Jira 티켓 생성 성공!

🎫 티켓 키: {new_issue.key}
📝 제목: {summary}
🔗 URL: {issue_url}
📂 프로젝트: {project_key}
🏷️ 타입: {issue_type}
"""
        
    except JIRAError as e:
        error_msg = str(e)
        if hasattr(e, 'status_code'):
            if e.status_code == 400:
                return f"❌ Jira 티켓 생성 실패: 잘못된 요청입니다. 프로젝트 키({project_key})나 이슈 타입({issue_type})을 확인하세요.\n상세: {error_msg}"
            elif e.status_code == 401:
                return "❌ Jira 인증 실패: API 토큰이나 이메일을 확인하세요."
            elif e.status_code == 403:
                return f"❌ Jira 권한 없음: 프로젝트 {project_key}에 티켓을 생성할 권한이 없습니다."
            elif e.status_code == 404:
                return f"❌ Jira 프로젝트를 찾을 수 없음: {project_key}가 존재하는지 확인하세요."
        return f"❌ Jira API 오류: {error_msg}"
    except ValueError as e:
        return f"❌ 설정 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 티켓 생성 중 예상치 못한 오류: {str(e)}"


@tool
def get_jira_issue(issue_key: str) -> str:
    """Jira 티켓 정보를 조회합니다.
    
    Args:
        issue_key: Jira 티켓 키 (예: PROJ-123)
    
    Returns:
        티켓 정보
    """
    try:
        jira = get_jira_client()
        issue = jira.issue(issue_key)
        
        server = os.getenv("JIRA_SERVER", "")
        issue_url = f"{server}/browse/{issue_key}"
        
        return f"""📋 Jira 티켓: {issue.key}

📝 제목: {issue.fields.summary}
📄 설명: {issue.fields.description or 'N/A'}
🏷️ 타입: {issue.fields.issuetype.name}
📊 상태: {issue.fields.status.name}
👤 담당자: {issue.fields.assignee.displayName if issue.fields.assignee else 'Unassigned'}
📅 생성일: {issue.fields.created}
🔗 URL: {issue_url}
"""
        
    except JIRAError as e:
        if hasattr(e, 'status_code') and e.status_code == 404:
            return f"❌ Jira 티켓을 찾을 수 없음: {issue_key}"
        return f"❌ Jira API 오류: {str(e)}"
    except Exception as e:
        return f"❌ Jira 티켓 조회 중 오류: {str(e)}"
