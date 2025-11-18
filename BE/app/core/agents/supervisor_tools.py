"""
Supervisor Tools - 모든 도구를 통합 관리하고 워크플로우를 실행하는 메타 도구
"""
from typing import List
from langchain_core.tools import tool
import json

from app.core.agents.tools.platforms.discord_tools import discord_send_message, discord_get_messages
from app.core.agents.tools.platforms.notion_tools import (
    notion_search_all_pages, 
    notion_search_pages_by_date,
    notion_search_recent_pages, 
    notion_search_all_pages_with_content,
    notion_search_recent_pages_with_content,
    notion_create_page
)
from app.core.agents.tools.platforms.github_tools import github_create_issue, github_list_issues, github_get_repo_info
from app.core.agents.tools.platforms.slack_tools import slack_send_message, slack_list_channels, slack_get_channel_messages
from app.core.agents.tools.platforms.mattermost_tools import mattermost_read_channel, mattermost_send_message, mattermost_list_channels
from app.core.agents.tools.platforms.jira_tools import jira_create_issue, jira_search_issues, jira_update_issue, jira_add_comment

# 모든 도구를 딕셔너리로 매핑
AVAILABLE_TOOLS = {
    # Discord
    "discord_send_message": discord_send_message,
    "discord_get_messages": discord_get_messages,
    # Notion
    "notion_search_all_pages": notion_search_all_pages,
    "notion_search_pages_by_date": notion_search_pages_by_date,
    "notion_search_recent_pages": notion_search_recent_pages,
    "notion_search_all_pages_with_content": notion_search_all_pages_with_content,
    "notion_search_recent_pages_with_content": notion_search_recent_pages_with_content,
    "notion_create_page": notion_create_page,
    # GitHub
    "github_create_issue": github_create_issue,
    "github_list_issues": github_list_issues,
    "github_get_repo_info": github_get_repo_info,
    # Slack
    "slack_send_message": slack_send_message,
    "slack_list_channels": slack_list_channels,
    "slack_get_channel_messages": slack_get_channel_messages,
    # Mattermost
    "mattermost_read_channel": mattermost_read_channel,
    "mattermost_send_message": mattermost_send_message,
    "mattermost_list_channels": mattermost_list_channels,
    # Jira
    "jira_create_issue": jira_create_issue,
    "jira_search_issues": jira_search_issues,
    "jira_update_issue": jira_update_issue,
    "jira_add_comment": jira_add_comment,
}


@tool
def list_available_tools() -> str:
    """사용 가능한 모든 도구의 목록과 설명을 반환합니다.
    
    각 도구의 이름, 설명, 파라미터 정보를 제공하여 어떤 도구를 사용할지 결정할 수 있습니다.
    
    Returns:
        도구 목록과 각 도구의 상세 정보
    """
    result = "🛠️ 사용 가능한 도구 목록:\n\n"
    
    tools_by_category = {
        "Discord": [],
        "Notion": [],
        "GitHub": [],
        "Jira": [],
        "Mattermost": [],
        "Slack": []
    }
    
    for tool_name, tool_func in AVAILABLE_TOOLS.items():
        # 카테고리 분류
        category = "기타"
        if tool_name.startswith("discord_"):
            category = "Discord"
        elif tool_name.startswith("notion_"):
            category = "Notion"
        elif tool_name.startswith("github_"):
            category = "GitHub"
        elif tool_name.startswith("jira_"):
            category = "Jira"
        elif "mattermost" in tool_name.lower():
            category = "Mattermost"
        elif tool_name.startswith("slack_"):
            category = "Slack"
        
        # 도구 정보 추출
        description = tool_func.description or "설명 없음"
        
        tools_by_category[category].append({
            "name": tool_name,
            "description": description.split('\n')[0]  # 첫 줄만 사용
        })
    
    # 카테고리별로 출력
    for category, tools in tools_by_category.items():
        if tools:
            result += f"📁 {category}:\n"
            for tool_info in tools:
                result += f"  • {tool_info['name']}: {tool_info['description']}\n"
            result += "\n"
    
    result += "\n💡 특정 도구의 상세 정보를 보려면 get_tool_info('도구이름')을 사용하세요."
    
    return result


@tool
def suggest_workflow(task_description: str) -> str:
    """작업 설명을 기반으로 적절한 워크플로우를 제안합니다.
    
    Args:
        task_description: 수행하려는 작업에 대한 자연어 설명
    
    Returns:
        제안된 워크플로우와 사용할 도구들
    """
    result = f"💡 작업 분석: {task_description}\n\n"
    
    # 키워드 기반 도구 추천
    suggestions = []
    
    keywords_map = {
        "discord": ["discord_send_message", "discord_get_messages"],
        "디스코드": ["discord_send_message", "discord_get_messages"],
        "notion": ["notion_search_all_pages", "notion_search_recent_pages", "notion_search_recent_pages_with_content"],
        "노션": ["notion_search_all_pages", "notion_search_recent_pages", "notion_search_recent_pages_with_content"],
        "github": ["github_create_issue", "github_list_issues", "github_get_repo_info"],
        "깃허브": ["github_create_issue", "github_list_issues", "github_get_repo_info"],
        "jira": ["jira_create_issue", "jira_search_issues", "jira_add_comment"],
        "지라": ["jira_create_issue", "jira_search_issues", "jira_add_comment"],
        "slack": ["slack_get_channel_messages", "slack_post_message", "slack_list_channels"],
        "슬랙": ["slack_get_channel_messages", "slack_post_message", "slack_list_channels"],
        "mattermost": ["mattermost_send_message", "mattermost_read_channel", "mattermost_list_channels"],
        "메터모스트": ["mattermost_send_message", "mattermost_read_channel", "mattermost_list_channels"],
    }
    
    task_lower = task_description.lower()
    
    for keyword, tools in keywords_map.items():
        if keyword in task_lower:
            for tool in tools:
                if tool in AVAILABLE_TOOLS:
                    suggestions.append(tool)
    
    if suggestions:
        result += "🎯 추천 도구:\n"
        for tool_name in suggestions:
            tool_func = AVAILABLE_TOOLS[tool_name]
            desc = tool_func.description.split('\n')[0] if tool_func.description else ""
            result += f"  • {tool_name}: {desc}\n"
        
        result += "\n📝 워크플로우 예시:\n"
        result += "["
        for i, tool_name in enumerate(suggestions[:3]):  # 최대 3개만
            result += f'  {{"tool": "{tool_name}", "params": {{}}}}'
            if i < len(suggestions[:3]) - 1:
                result += ","
            result += "\n"
        result += "]\n"
    else:
        result += "❓ 구체적인 도구를 추천하기 어렵습니다.\n"
        result += "list_available_tools()를 사용해 사용 가능한 도구를 확인하세요."
    
    return result


@tool
def get_tool_info(tool_name: str) -> str:
    """특정 도구의 상세 정보를 조회합니다.
    
    Args:
        tool_name: 조회할 도구의 이름 (예: 'discord_send_message')
    
    Returns:
        도구의 상세 설명, 파라미터, 사용 예시
    """
    if tool_name not in AVAILABLE_TOOLS:
        available = ", ".join(AVAILABLE_TOOLS.keys())
        return f"❌ '{tool_name}' 도구를 찾을 수 없습니다.\n\n사용 가능한 도구: {available}"
    
    tool_func = AVAILABLE_TOOLS[tool_name]
    
    result = f"🔧 도구 정보: {tool_name}\n\n"
    result += f"📝 설명:\n{tool_func.description}\n\n"
    
    # 파라미터 정보
    if hasattr(tool_func, 'args_schema') and tool_func.args_schema:
        result += "📋 파라미터:\n"
        schema = tool_func.args_schema.schema()
        properties = schema.get('properties', {})
        required = schema.get('required', [])
        
        for param_name, param_info in properties.items():
            param_type = param_info.get('type', 'any')
            param_desc = param_info.get('description', '')
            is_required = " (필수)" if param_name in required else " (선택)"
            result += f"  • {param_name} ({param_type}){is_required}: {param_desc}\n"
    
    return result


@tool
def execute_workflow(workflow_json: str) -> str:
    """여러 도구를 순차적으로 실행하는 워크플로우를 실행합니다.
    
    Args:
        workflow_json: JSON 형식의 워크플로우 정의
            예시: '[{"tool": "discord_send_message", "params": {"message": "Hello"}}, 
                    {"tool": "slack_post_message", "params": {"channel": "#general", "text": "Done"}}]'
    
    Returns:
        각 단계의 실행 결과
    """
    try:
        workflow = json.loads(workflow_json)
        
        if not isinstance(workflow, list):
            return "❌ 워크플로우는 리스트 형식이어야 합니다."
        
        results = []
        result_summary = "🔄 워크플로우 실행 결과:\n\n"
        
        for idx, step in enumerate(workflow, 1):
            tool_name = step.get("tool")
            params = step.get("params", {})
            
            if not tool_name:
                error_msg = f"❌ 단계 {idx}: 도구 이름이 지정되지 않았습니다."
                results.append({"step": idx, "ok": False, "error": error_msg})
                result_summary += f"{error_msg}\n"
                continue
            
            if tool_name not in AVAILABLE_TOOLS:
                error_msg = f"❌ 단계 {idx}: '{tool_name}' 도구를 찾을 수 없습니다."
                results.append({"step": idx, "tool": tool_name, "ok": False, "error": error_msg})
                result_summary += f"{error_msg}\n"
                continue
            
            try:
                tool_func = AVAILABLE_TOOLS[tool_name]
                result = tool_func.invoke(params)
                
                results.append({
                    "step": idx,
                    "tool": tool_name,
                    "ok": True,
                    "result": result
                })
                
                result_summary += f"✅ 단계 {idx} ({tool_name}): 성공\n"
                result_summary += f"   결과: {str(result)[:100]}...\n\n"
                
            except Exception as e:
                error_msg = f"오류 발생: {str(e)}"
                results.append({
                    "step": idx,
                    "tool": tool_name,
                    "ok": False,
                    "error": error_msg
                })
                result_summary += f"❌ 단계 {idx} ({tool_name}): 실패\n"
                result_summary += f"   오류: {error_msg}\n\n"
        
        return result_summary
        
    except json.JSONDecodeError as e:
        return f"❌ JSON 파싱 오류: {str(e)}\n워크플로우는 올바른 JSON 형식이어야 합니다."
    except Exception as e:
        return f"❌ 워크플로우 실행 중 오류: {str(e)}"


def get_all_tools() -> List:
    """모든 도구를 리스트로 반환 (LangChain Agent에서 사용)"""
    tools = list(AVAILABLE_TOOLS.values())
    # Supervisor 도구도 추가
    tools.extend([
        list_available_tools,
        get_tool_info,
        execute_workflow,
        suggest_workflow
    ])
    return tools
