"""
Jira Tools - Jira API를 활용한 이슈 관리
"""
from typing import Optional

from fastapi import HTTPException
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from jira import JIRA
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.crud import crud_auth, crud_token
from app.models.tokens import TokenSource
from app.db.session import AsyncSessionFactory
from app.utils.encryption import decrypt_value


async def get_jira_client(team_id: int, user_id: str, db: AsyncSession) -> JIRA:
    """
    Jira 클라이언트 생성

    1. Server URL: 환경 변수(settings.JIRA_SERVER) 사용
    2. Email: user_id로 User 테이블을 조회하여 email 사용
    3. API Token: team_id로 Token 테이블을 조회하여 api_token 사용
    """
    if not settings.JIRA_SERVER:
        raise HTTPException(status_code=500,
                            detail="시스템 설정에 JIRA_SERVER가 누락되었습니다.")
    user = await crud_auth.get_user_by_user_id(db, user_id)

    if not user:
        raise HTTPException(status_code=404,
                            detail=f"사용자(ID: {user_id})를 찾을 수 없습니다.")
    if not user.email:
        raise HTTPException(status_code=400,
                            detail=f"사용자(ID: {user_id})의 이메일 정보가 없습니다. Jira 연동을 위해 이메일이 필요합니다.")
    token = await crud_token.get_token_by_team_and_source(db, team_id,
                                                          TokenSource.JIRA)
    if not token or not token.api_token:
        raise HTTPException(status_code=404,
                            detail=f"팀(ID: {team_id})의 Jira 연동 토큰이 설정되지 않았습니다.")

    # 4. Jira 클라이언트 연결
    try:
        jira = JIRA(server=settings.JIRA_SERVER, basic_auth=(user.email, decrypt_value(token.api_token)))
        return jira
    except Exception as e:
        raise HTTPException(status_code=500,
                            detail=f"Jira 클라이언트 연결 실패: {str(e)}")


@tool(parse_docstring=True)
async def jira_list_projects(config: RunnableConfig) -> str:
    """
    Lists all projects available to the user in Jira.

    Use this tool when you need to find a valid `project_key` or when the user asks "What projects do we have?".

    Returns:
        str: A list of projects with their Keys and Names.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            # 2. Jira 클라이언트 생성
            jira = await get_jira_client(team_id, user_id, db)

            # 3. 프로젝트 목록 조회
            projects = jira.projects()

            if not projects:
                return "🔍 사용 가능한 Jira 프로젝트가 없습니다."

            result = f"📋 **Jira Project List ({len(projects)}):**\n"
            for project in projects:
                # project.key가 바로 우리가 필요한 'project_key'입니다.
                result += f"• **Key**: `{project.key}` | Name: {project.name}\n"

            return result
        except Exception as e:
            return f"❌ 프로젝트 목록 조회 실패: {str(e)}"

@tool(parse_docstring=True)
async def jira_get_issue_details(
    config: RunnableConfig,
    issue_key: str
) -> str:
    """
    Retrieves full details of a specific Jira issue, including description, comments, and status.

    Args:
        issue_key (str): The unique Jira issue key (e.g., "PROJ-123").

    Returns:
        str: Detailed text including summary, description, status, assignee, and recent comments.
    """
    # 1. Config에서 team_id, user_id 추출
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            # user_id 전달
            jira = await get_jira_client(team_id, user_id, db)

            # fields 파라미터로 필요한 필드만 가져와서 성능 최적화
            issue = jira.issue(issue_key,
                               fields='summary,description,status,assignee,comment,priority,created')

            # 1. 기본 정보 파싱
            summary = issue.fields.summary
            status = issue.fields.status.name
            assignee = issue.fields.assignee.displayName if issue.fields.assignee else "Unassigned"
            priority = issue.fields.priority.name if hasattr(issue.fields,
                                                             'priority') and issue.fields.priority else "None"
            description = issue.fields.description or "(No description)"

            result = (
                f"📄 **Issue Details: {issue_key}**\n"
                f"• **Summary**: {summary}\n"
                f"• **Status**: {status} (Priority: {priority})\n"
                f"• **Assignee**: {assignee}\n"
                f"• **Link**: {issue.permalink()}\n\n"
                f"📝 **Description**:\n{description[:1000]}...\n"  # 너무 길면 자름
            )

            # 2. 댓글 파싱 (협업 맥락 파악의 핵심)
            comments = issue.fields.comment.comments
            if comments:
                result += f"\n💬 **Recent Comments ({len(comments)}):**\n"
                # 최근 댓글 5개만 역순으로 보여줌
                for c in sorted(comments, key=lambda x: x.created,
                                reverse=True)[:5]:
                    author = c.author.displayName
                    body = c.body or ""
                    created = c.created[:10]  # YYYY-MM-DD
                    result += f"- [{created}] **{author}**: {body[:300]}\n"
            else:
                result += "\n💬 **Comments**: None\n"

            return result

        except Exception as e:
            return f"❌ 이슈 조회 실패 ({issue_key}): {str(e)}"

@tool(parse_docstring=True)
async def jira_search_issues(
    config: RunnableConfig,
    jql: str,
    limit: int = 10
) -> str:
    """
    Searches for Jira issues using JQL (Jira Query Language).

    The AI Agent must translate the user's natural language request into a valid JQL string. Do NOT ask the user for JQL directly.

    Args:
        jql (str): The JQL query string generated by the AI from the user's request. Examples: "project = 'PROJ' AND status = 'In Progress'", "assignee = currentUser() AND resolution = Unresolved", "text ~ 'error'".
        limit (int, optional): Max number of results. Defaults to 10.

    Returns:
        str: A summarized list of found issues.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            # user_id 전달
            jira = await get_jira_client(team_id, user_id, db)

            # 검색 시 필요한 필드만 명시
            issues = jira.search_issues(jql, maxResults=limit,
                                        fields="summary,status,assignee,priority")

            if not issues:
                return f"🔍 JQL '{jql}' 검색 결과가 없습니다."

            result = f"🔍 **Search Results ({len(issues)} found):**\n"
            for issue in issues:
                assignee = issue.fields.assignee.displayName if issue.fields.assignee else "Unassigned"
                status = issue.fields.status.name
                result += f"• [{issue.key}] {issue.fields.summary} (Status: {status}, Assignee: {assignee})\n"

            return result
        except Exception as e:
            return f"❌ JQL 검색 실패: {str(e)}"

@tool(parse_docstring=True)
async def jira_create_issue(
    config: RunnableConfig,
    summary: str,
    project_key: Optional[str] = None,
    description: str = None,
    issue_type: str = "Task",
    assignee: str = None
) -> str:
    """
    Creates a new Jira issue.
    Validates the project key against the actual Jira project list before creation.

    Args:
        summary (str): The title of the issue.
        project_key (str, optional): The project key or name (e.g., "DEV", "Backend"). If not provided, tries to use the team's default project from DB.
        description (str, optional): Detailed description.
        issue_type (str, optional): "Task", "Bug", "Story", "Epic" (Default: "Task").
        assignee (str, optional): Jira username or account ID to assign.

    Returns:
        str: Result message or a list of available projects for clarification.
    """
    # 1. Config에서 team_id, user_id 추출
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            jira = await get_jira_client(team_id, user_id, db)

            # 1. Jira에서 실제 접근 가능한 프로젝트 목록을 먼저 가져옵니다.
            all_projects = jira.projects()
            if not all_projects:
                return "❌ Jira에서 조회 가능한 프로젝트가 하나도 없습니다. 권한을 확인하세요."

            # 2. 타겟 프로젝트 후보군 선정
            candidates = []

            # 2-1. 사용자 입력값 (1순위)
            if project_key:
                candidates.append(project_key)

            # 2-2. DB 기본값 (2순위)
            token = await crud_token.get_token_by_team_and_source(db, team_id,
                                                                  TokenSource.JIRA)
            if token and token.project_name:
                db_default_project = decrypt_value(token.project_name)
                if db_default_project:
                    candidates.append(db_default_project)

            # 3. 매칭 로직 (Validation & Mapping)
            # 후보군(입력값 or DB값)이 실제 프로젝트 목록에 존재하는지 확인
            final_project_key = None

            for candidate in candidates:
                candidate_upper = candidate.upper().strip()  # 대소문자 무시 비교용

                for p in all_projects:
                    # 키(Key)가 일치하거나, 이름(Name)이 일치하는 경우를 찾음
                    if p.key.upper() == candidate_upper or p.name.upper() == candidate_upper:
                        final_project_key = p.key
                        break

                if final_project_key:
                    break

            # 4. 매칭 실패 또는 후보가 아예 없었던 경우 -> 목록 보여주며 되묻기
            if not final_project_key:
                # 목록 예쁘게 포맷팅
                project_list_str = "\n".join(
                    [f"- **{p.key}**: {p.name}" for p in all_projects])

                msg_prefix = "❓ **프로젝트를 찾을 수 없습니다.**" if candidates else "❓ **프로젝트가 지정되지 않았습니다.**"

                return (
                    f"{msg_prefix}\n\n"
                    f"입력하신 값이나 DB 설정값이 유효하지 않습니다. 사용자에게 아래 목록을 보여주고 선택하게 해주세요:\n"
                    f"{project_list_str}"
                )

            # 5. 검증된 키(final_project_key)로 이슈 생성
            issue_dict = {
                'project': {'key': final_project_key},
                'summary': summary,
                'description': description or '',
                'issuetype': {'name': issue_type},
            }

            if assignee:
                issue_dict['assignee'] = {'name': assignee}

            new_issue = jira.create_issue(fields=issue_dict)

            return (
                f"✅ **Issue Created Successfully!**\n"
                f"• Project: {final_project_key}\n"
                f"• Key: {new_issue.key}\n"
                f"• Link: {new_issue.permalink()}\n"
                f"• Type: {issue_type}"
            )

        except Exception as e:
            return f"❌ 이슈 생성 실패: {str(e)}"

@tool(parse_docstring=True)
async def jira_transition_issue(
    config: RunnableConfig,
    issue_key: str,
    target_status: str
) -> str:
    """
    Changes the status of a Jira issue (e.g., To Do -> In Progress -> Done).

    This tool first checks available transitions for the issue. If `target_status` matches loosely,
    it performs the transition.

    Args:
        issue_key (str): The issue key (e.g., "PROJ-55").
        target_status (str): The desired status name (e.g., "Done", "In Progress", "Review").

    Returns:
        str: Success or failure message listing available statuses if failed.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            # user_id 전달
            jira = await get_jira_client(team_id, user_id, db)
            issue = jira.issue(issue_key)

            # 1. 가능한 상태 변경 목록 조회
            transitions = jira.transitions(issue)
            available_transitions = {t['name'].lower(): t['id'] for t in
                                     transitions}

            # 2. 매칭 시도 (대소문자 무시)
            target_lower = target_status.lower()
            transition_id = available_transitions.get(target_lower)

            if not transition_id:
                # 정확한 매칭이 없으면 유사한 것을 찾거나 목록을 반환
                avail_list = ", ".join([t['name'] for t in transitions])
                return (
                    f"❌ 상태 변경 실패: '{target_status}' 상태로 변경할 수 없습니다.\n"
                    f"💡 현재 '{issue_key}'에서 가능한 상태 변경 목록: [{avail_list}]"
                )

            # 3. 상태 변경 실행
            jira.transition_issue(issue, transition_id)
            return f"✅ 상태 변경 완료: {issue_key} ➡️ {target_status}"

        except Exception as e:
            return f"❌ 상태 변경 중 오류 발생: {str(e)}"

@tool(parse_docstring=True)
async def jira_add_comment(
    config: RunnableConfig,
    issue_key: str,
    comment: str
) -> str:
    """
    Adds a comment to a Jira issue.

    Args:
        issue_key (str): The issue key.
        comment (str): The comment text to add.

    Returns:
        str: Success or failure message.
    """
    configuration = config.get("configurable", {})
    team_id = configuration.get("team_id")
    user_id = configuration.get("user_id")

    if not team_id or not user_id:
        return "❌ 오류: 시스템 컨텍스트에서 Team ID 또는 User ID를 찾을 수 없습니다."

    async with AsyncSessionFactory() as db:
        try:
            # user_id 전달
            jira = await get_jira_client(team_id, user_id, db)
            jira.add_comment(issue_key, comment)
            return f"✅ 댓글 등록 완료 ({issue_key}):\n\"{comment}\""
        except Exception as e:
            return f"❌ 댓글 등록 실패: {str(e)}"