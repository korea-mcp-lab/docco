"""
통합 Tools 테스트 Streamlit 앱
모든 SDK 도구들을 대화형으로 테스트하고 실행 로그를 확인할 수 있습니다.
"""
import streamlit as st
import asyncio
from datetime import datetime
import json
from typing import Dict, Any
import inspect
import os
import sys
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 프로젝트 루트를 Python 경로에 추가
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 도구 임포트 (이제 agent_V3가 인식됨)
from agent_V3.tool.tools import (
    ALL_TOOLS,
    NOTION_TOOLS,
    DISCORD_TOOLS,
    SLACK_TOOLS,
    JIRA_TOOLS,
    MATTERMOST_TOOLS,
    GITHUB_TOOLS,
    get_all_tool_names
)

# 페이지 설정
st.set_page_config(
    page_title="통합 Tools 테스터",
    page_icon="🛠️",
    layout="wide"
)

# 세션 상태 초기화
if "execution_log" not in st.session_state:
    st.session_state.execution_log = []

if "selected_tool" not in st.session_state:
    st.session_state.selected_tool = None

# 타이틀
st.title("🛠️ 통합 Tools 테스터")
st.markdown("---")

# 사이드바 - 카테고리 및 도구 선택
st.sidebar.header("🔧 도구 선택")

# 카테고리 선택
categories = {
    "📄 Notion (5개)": NOTION_TOOLS,
    "💬 Discord (2개)": DISCORD_TOOLS,
    "💼 Slack (2개)": SLACK_TOOLS,
    "🎫 Jira (2개)": JIRA_TOOLS,  # 1개 → 2개로 변경
    "📢 Mattermost (2개)": MATTERMOST_TOOLS,
    "🐙 GitHub (2개)": GITHUB_TOOLS,
}

selected_category = st.sidebar.selectbox(
    "카테고리 선택:",
    list(categories.keys())
)

# 선택된 카테고리의 도구들
tools_in_category = categories[selected_category]

# 도구 선택
tool_names = [tool.name for tool in tools_in_category]
selected_tool_name = st.sidebar.selectbox(
    "도구 선택:",
    tool_names
)

# 선택된 도구 찾기
selected_tool = next((tool for tool in tools_in_category if tool.name == selected_tool_name), None)

st.sidebar.markdown("---")

# 통계
st.sidebar.info(f"""
**📊 통계**
- 전체 도구: {len(ALL_TOOLS)}개
- 실행 기록: {len(st.session_state.execution_log)}개
""")

# 실행 로그 초기화 버튼
if st.sidebar.button("🗑️ 실행 로그 초기화"):
    st.session_state.execution_log = []
    st.sidebar.success("로그가 초기화되었습니다!")

st.sidebar.markdown("---")
st.sidebar.markdown("""
**💡 Tip**
- 각 도구의 설명을 읽고 필요한 파라미터를 입력하세요
- 실행 결과는 실시간으로 표시됩니다
- 실행 로그는 하단에서 확인 가능합니다
""")

# 메인 컨텐츠
if selected_tool:
    st.header(f"🔧 {selected_tool.name}")
    st.markdown(f"**설명:** {selected_tool.description}")
    
    # 도구 정보 표시
    with st.expander("📋 도구 상세 정보", expanded=False):
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"**이름:** `{selected_tool.name}`")
            st.markdown(f"**타입:** `{type(selected_tool).__name__}`")
        
        with col2:
            # 파라미터 정보
            if hasattr(selected_tool, 'args_schema') and selected_tool.args_schema:
                st.markdown("**파라미터:**")
                # Pydantic V2 호환
                try:
                    schema = selected_tool.args_schema.model_json_schema()
                except AttributeError:
                    schema = selected_tool.args_schema.schema()
                
                if 'properties' in schema:
                    for param_name, param_info in schema['properties'].items():
                        param_type = param_info.get('type', 'unknown')
                        st.text(f"  • {param_name}: {param_type}")
    
    st.markdown("---")
    
    # 도구별 입력 폼
    st.subheader("📝 파라미터 입력")
    
    # 환경 변수 사용 여부 체크박스
    use_env = st.checkbox("🔐 .env 파일의 값 사용 (권장)", value=True)
    
    params = {}
    
    # ========================================
    # Notion 도구 파라미터
    # ========================================
    if selected_tool in NOTION_TOOLS:
        if "all" in selected_tool.name:
            st.info("이 도구는 파라미터가 필요하지 않습니다.")
        elif "by_date" in selected_tool.name:
            params["date"] = st.date_input("검색 시작 날짜", value=datetime.now()).strftime("%Y-%m-%d")
        elif "recent" in selected_tool.name:
            params["days"] = st.slider("검색 기간 (일)", 1, 30, 7)
    
    # ========================================
    # Discord 도구 파라미터
    # ========================================
    elif selected_tool in DISCORD_TOOLS:
        if "send" in selected_tool.name:
            default_webhook = os.getenv("DISCORD_WEBHOOK_URL", "") if use_env else ""
            params["webhook_url"] = st.text_input(
                "Discord Webhook URL", 
                value=default_webhook,
                placeholder="https://discord.com/api/webhooks/...",
                help="💡 .env 파일의 DISCORD_WEBHOOK_URL 사용"
            )
            params["message"] = st.text_area("메시지 내용", placeholder="전송할 메시지를 입력하세요")
        else:
            default_channel_id = os.getenv("DISCORD_CHANNEL_ID", "") if use_env else ""
            default_bot_token = os.getenv("DISCORD_BOT_TOKEN", "") if use_env else ""
            
            params["channel_id"] = st.text_input(
                "채널 ID", 
                value=default_channel_id,
                placeholder="예: 1234567890123456789",
                help="💡 .env 파일의 DISCORD_CHANNEL_ID 사용"
            )
            params["bot_token"] = st.text_input(
                "Discord Bot Token",
                value=default_bot_token,
                type="password",
                placeholder="Discord Bot Token",
                help="💡 .env 파일의 DISCORD_BOT_TOKEN 사용"
            )
            params["limit"] = st.slider("가져올 메시지 수", 10, 100, 50)
        
        if use_env:
            webhook = os.getenv('DISCORD_WEBHOOK_URL', '')
            channel_id = os.getenv('DISCORD_CHANNEL_ID', '')
            bot_token = os.getenv('DISCORD_BOT_TOKEN', '')
            masked_webhook = webhook[:50] + "..." if len(webhook) > 50 else "N/A"
            masked_token = bot_token[:20] + "..." if len(bot_token) > 20 else "N/A"
            st.info(f"🔐 .env 설정:\n- Webhook: {masked_webhook}\n- Channel ID: {channel_id}\n- Bot Token: {masked_token}")

    # ========================================
    # Slack 도구 파라미터
    # ========================================
    elif selected_tool in SLACK_TOOLS:
        default_token = os.getenv("SLACK_BOT_TOKEN", "") if use_env else ""
        default_channel = os.getenv("DEFAULT_SUMMARY_CHANNEL", "") if use_env else ""
        
        st.info("💡 **Slack 채널 ID 확인 방법:**\n"
                "1. Slack에서 채널 우클릭\n"
                "2. '링크 복사' 선택\n"
                "3. URL 끝의 C로 시작하는 부분이 채널 ID입니다\n"
                "   예: `.../archives/C1234567890` → **C1234567890**")
        
        if "send" in selected_tool.name:
            params["token"] = st.text_input(
                "Slack Bot Token", 
                value=default_token,
                type="password",
                placeholder="xoxb-...",
                help="💡 .env 파일의 SLACK_BOT_TOKEN 사용"
            )
            
            # 채널 입력 방식 선택
            channel_input_type = st.radio(
                "채널 입력 방식:",
                ["채널 ID (권장)", "채널 이름"],
                horizontal=True
            )
            
            if channel_input_type == "채널 ID (권장)":
                params["channel"] = st.text_input(
                    "채널 ID", 
                    placeholder="예: C1234567890 (C로 시작)",
                    help="💡 채널 우클릭 → 링크 복사 → URL 끝부분"
                )
            else:
                params["channel"] = st.text_input(
                    "채널 이름", 
                    value=default_channel,
                    placeholder="예: backend (# 없이)",
                    help="⚠️ 채널 이름은 권한 문제로 작동하지 않을 수 있습니다"
                )
            
            params["message"] = st.text_area("메시지 내용", placeholder="전송할 메시지를 입력하세요")
        else:
            params["token"] = st.text_input(
                "Slack Bot Token", 
                value=default_token,
                type="password",
                placeholder="xoxb-...",
                help="💡 .env 파일의 SLACK_BOT_TOKEN 사용"
            )
            
            # 채널 입력 방식 선택
            channel_input_type = st.radio(
                "채널 입력 방식:",
                ["채널 ID (권장)", "채널 이름"],
                horizontal=True
            )
            
            if channel_input_type == "채널 ID (권장)":
                params["channel"] = st.text_input(
                    "채널 ID", 
                    placeholder="예: C1234567890 (C로 시작)",
                    help="💡 채널 우클릭 → 링크 복사 → URL 끝부분"
                )
            else:
                params["channel"] = st.text_input(
                    "채널 이름", 
                    value=default_channel,
                    placeholder="예: backend (# 없이)",
                    help="⚠️ 채널 이름은 권한 문제로 작동하지 않을 수 있습니다"
                )
            
            params["limit"] = st.slider("가져올 메시지 수", 10, 100, 50)
        
        if use_env:
            token = os.getenv('SLACK_BOT_TOKEN', '')
            masked_token = token[:20] + "..." if len(token) > 20 else "N/A"
            st.success(f"🔐 .env 설정: Token ({masked_token})")
    
    # ========================================
    # Jira 도구 파라미터
    # ========================================
    elif selected_tool in JIRA_TOOLS:
        col1, col2 = st.columns(2)
        
        with col1:
            params["project_key"] = st.text_input("프로젝트 키", placeholder="예: PROJ")
            params["summary"] = st.text_input("티켓 제목", placeholder="티켓 제목을 입력하세요")
        
        with col2:
            params["issue_type"] = st.selectbox("이슈 타입", ["Task", "Bug", "Story", "Epic"])
            params["description"] = st.text_area("티켓 설명", placeholder="상세 설명을 입력하세요")
        
        if use_env:
            st.info(f"🔐 .env 설정: {os.getenv('JIRA_SERVER', 'N/A')} (이메일: {os.getenv('JIRA_EMAIL', 'N/A')})")
    
    # ========================================
    # Mattermost 도구 파라미터
    # ========================================
    elif selected_tool in MATTERMOST_TOOLS:
        params["channel_id"] = st.text_input("채널 ID", placeholder="예: abcd1234efgh5678")
        
        if "send" in selected_tool.name:
            params["message"] = st.text_area("메시지 내용", placeholder="전송할 메시지를 입력하세요")
        else:
            params["limit"] = st.slider("가져올 메시지 수", 10, 100, 50)
        
        if use_env:
            st.info(f"🔐 .env 설정: {os.getenv('MATTERMOST_URL', 'N/A')}")
    
    # ========================================
    # GitHub 도구 파라미터
    # ========================================
    elif selected_tool in GITHUB_TOOLS:
        params["repo_name"] = st.text_input("레포지토리 이름", placeholder="예: microsoft/vscode")
        
        if "list" in selected_tool.name:
            params["path"] = st.text_input("경로 (선택사항)", placeholder="예: src/ (루트는 빈칸)")
        else:
            params["include_readme"] = st.checkbox("README 포함", value=True)
        
        if use_env:
            token = os.getenv('GITHUB_API_TOKEN', '')
            masked_token = token[:10] + "..." if len(token) > 10 else "N/A"
            st.info(f"🔐 .env 설정: GitHub Token ({masked_token})")
    
    st.markdown("---")
    
    # 실행 버튼
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        execute_button = st.button("▶️ 도구 실행", type="primary", use_container_width=True)
    
    with col2:
        if st.button("📋 파라미터 복사", use_container_width=True):
            st.code(json.dumps(params, indent=2, ensure_ascii=False))
    
    with col3:
        if st.button("🔄 초기화", use_container_width=True):
            st.rerun()
    
    # 도구 실행
    if execute_button:
        # 필수 파라미터 검증
        if selected_tool in DISCORD_TOOLS:
            if "send" in selected_tool.name and not params.get("webhook_url"):
                st.error("❌ Discord Webhook URL을 입력해주세요!")
                st.stop()
            elif "send" not in selected_tool.name:
                if not params.get("channel_id"):
                    st.error("❌ 채널 ID를 입력해주세요!")
                    st.stop()
                if not params.get("bot_token"):
                    st.error("❌ Discord Bot Token을 입력해주세요!")
                    st.stop()

        if selected_tool in SLACK_TOOLS:
            if not params.get("token") or not params.get("channel"):
                st.error("❌ Slack Token과 채널 이름을 입력해주세요!")
                st.stop()
        
        if selected_tool in MATTERMOST_TOOLS:
            if not params.get("channel_id"):
                st.error("❌ 채널 ID를 입력해주세요!")
                st.stop()
        
        if selected_tool in GITHUB_TOOLS:
            if not params.get("repo_name"):
                st.error("❌ 레포지토리 이름을 입력해주세요!")
                st.stop()
        
        if selected_tool in JIRA_TOOLS:
            if not params.get("project_key") or not params.get("summary"):
                st.error("❌ 프로젝트 키와 티켓 제목을 입력해주세요!")
                st.stop()
        
        # 실행 시작
        start_time = datetime.now()
        
        with st.spinner(f"🔄 {selected_tool.name} 실행 중..."):
            try:
                # 도구 실행 방식 개선
                result = None
                
                # 1. invoke 메서드 시도 (권장)
                try:
                    result = selected_tool.invoke(params)
                except Exception as e1:
                    # 2. _run 메서드 시도
                    try:
                        result = selected_tool._run(**params)
                    except Exception as e2:
                        # 3. run 메서드 시도
                        try:
                            if inspect.iscoroutinefunction(selected_tool.run):
                                result = asyncio.run(selected_tool.run(**params))
                            else:
                                result = selected_tool.run(**params)
                        except Exception as e3:
                            # 4. 비동기 _arun 시도 (config 포함)
                            try:
                                result = asyncio.run(selected_tool._arun(**params, config={}))
                            except Exception as e4:
                                # 모든 방법 실패
                                raise Exception(
                                    f"도구 실행 실패:\n"
                                    f"invoke: {str(e1)}\n"
                                    f"_run: {str(e2)}\n"
                                    f"run: {str(e3)}\n"
                                    f"_arun: {str(e4)}"
                                )
                
                end_time = datetime.now()
                duration = (end_time - start_time).total_seconds()
                
                # 실행 로그 저장
                log_entry = {
                    "timestamp": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "tool_name": selected_tool.name,
                    "category": selected_category,
                    "params": params,
                    "duration": f"{duration:.2f}s",
                    "success": True,
                    "result": result
                }
                st.session_state.execution_log.insert(0, log_entry)
                
                # 결과 표시
                st.success(f"✅ 실행 완료! (소요 시간: {duration:.2f}초)")
                
                st.markdown("### 📤 실행 결과")
                
                # 결과를 예쁘게 표시
                if isinstance(result, dict):
                    st.json(result)
                else:
                    st.markdown(result)
                
                # 다운로드 버튼
                st.download_button(
                    label="💾 결과 다운로드 (JSON)",
                    data=json.dumps(log_entry, ensure_ascii=False, indent=2),
                    file_name=f"{selected_tool.name}_{start_time.strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
                
            except Exception as e:
                end_time = datetime.now()
                duration = (end_time - start_time).total_seconds()
                
                # 오류 로그 저장
                log_entry = {
                    "timestamp": start_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "tool_name": selected_tool.name,
                    "category": selected_category,
                    "params": params,
                    "duration": f"{duration:.2f}s",
                    "success": False,
                    "error": str(e)
                }
                st.session_state.execution_log.insert(0, log_entry)
                
                st.error(f"❌ 실행 실패!")
                st.exception(e)

# 실행 로그 표시
st.markdown("---")
st.header("📜 실행 로그")

if st.session_state.execution_log:
    # 필터 옵션
    col1, col2 = st.columns(2)
    
    with col1:
        show_success_only = st.checkbox("성공한 실행만 보기", value=False)
    
    with col2:
        filter_category = st.selectbox(
            "카테고리 필터:",
            ["전체"] + list(categories.keys())
        )
    
    # 로그 필터링
    filtered_logs = st.session_state.execution_log
    
    if show_success_only:
        filtered_logs = [log for log in filtered_logs if log.get("success")]
    
    if filter_category != "전체":
        filtered_logs = [log for log in filtered_logs if log.get("category") == filter_category]
    
    st.markdown(f"**총 {len(filtered_logs)}개의 로그**")
    
    # 로그 표시
    for i, log in enumerate(filtered_logs[:10], 1):
        with st.expander(
            f"{'✅' if log['success'] else '❌'} [{log['timestamp']}] {log['tool_name']} ({log['duration']})",
            expanded=(i == 1)
        ):
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("**파라미터:**")
                st.json(log.get("params", {}))
            
            with col2:
                if log["success"]:
                    st.markdown("**결과:**")
                    result = log.get("result", "")
                    if isinstance(result, str):
                        st.text_area("", value=result[:500], height=150, key=f"result_{i}", disabled=True)
                    else:
                        st.json(result)
                else:
                    st.markdown("**오류:**")
                    st.error(log.get("error", "알 수 없는 오류"))
    
    if len(filtered_logs) > 10:
        st.info(f"ℹ️ 최근 10개만 표시됩니다. 전체 {len(filtered_logs)}개")
    
    # 전체 로그 다운로드
    st.download_button(
        label="💾 전체 로그 다운로드",
        data=json.dumps(st.session_state.execution_log, ensure_ascii=False, indent=2),
        file_name=f"tool_execution_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
        mime="application/json"
    )
else:
    st.info("ℹ️ 아직 실행된 도구가 없습니다. 위에서 도구를 선택하고 실행해보세요!")

# 푸터
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>🛠️ 통합 Tools 테스터 v1.0</p>
    <p>💡 Tip: 각 도구의 실행 결과를 확인하고 로그를 다운로드할 수 있습니다.</p>
    <p>🔧 환경 변수는 .env 파일에 올바르게 설정되어 있어야 합니다.</p>
</div>
""", unsafe_allow_html=True)

# 전체 도구 목록 (숨김)
with st.expander("📚 전체 도구 목록 보기"):
    st.markdown("### 전체 등록된 도구")
    
    for category_name, tools in categories.items():
        st.markdown(f"#### {category_name}")
        for tool in tools:
            st.markdown(f"- **{tool.name}**: {tool.description}")
