"""
Streamlit Chat App - Supervisor Agent와 대화하는 채팅 인터페이스
"""
import streamlit as st
import sys
import os
from datetime import datetime
import traceback
import asyncio
from tool.supervisor_server import SupervisorAgent

# tool 디렉토리를 Python 경로에 추가
tool_dir = os.path.join(os.path.dirname(__file__), 'tool')
if tool_dir not in sys.path:
    sys.path.insert(0, tool_dir)

# agent 디렉토리를 Python 경로에 추가
agent_dir = os.path.join(os.path.dirname(__file__), 'agent')
if agent_dir not in sys.path:
    sys.path.insert(0, agent_dir)


# 페이지 설정
st.set_page_config(
    page_title="AI Supervisor Chat",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 스타일 설정
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        text-align: center;
        color: #666;
        margin-bottom: 2rem;
        font-size: 1.1rem;
    }
    .stChatMessage {
        border-radius: 10px;
        padding: 10px;
        margin: 5px 0;
    }
    .tool-status {
        padding: 10px;
        border-radius: 8px;
        margin: 5px 0;
    }
    .tool-available {
        background-color: #d4edda;
        border-left: 4px solid #28a745;
    }
    .tool-unavailable {
        background-color: #f8d7da;
        border-left: 4px solid #dc3545;
    }
    .example-box {
        background-color: #f0f2f6;
        padding: 15px;
        border-radius: 10px;
        margin: 10px 0;
    }
    .metric-card {
        background-color: #ffffff;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 10px 0;
    }
</style>
""", unsafe_allow_html=True)

# 세션 상태 초기화
if "messages" not in st.session_state:
    st.session_state.messages = []

if "agent" not in st.session_state:
    with st.spinner("🤖 AI Supervisor 초기화 중..."):
        try:
            # verbose=False로 설정하여 Streamlit과 호환되도록 함
            st.session_state.agent = SupervisorAgent(verbose=False)
            st.session_state.agent_ready = True
            st.session_state.init_time = datetime.now()
        except Exception as e:
            st.session_state.agent_ready = False
            error_details = traceback.format_exc()
            st.error(f"❌ Agent 초기화 실패: {str(e)}")
            with st.expander("상세 오류 정보"):
                st.code(error_details)

if "message_count" not in st.session_state:
    st.session_state.message_count = 0

if "agent_type" not in st.session_state:
    st.session_state.agent_type = "basic"  # "basic" 또는 "dynamic"

# 비동기 함수를 동기적으로 실행하는 헬퍼 함수
def run_async(coro):
    """비동기 함수를 Streamlit에서 실행"""
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(coro)

# Dynamic Agent를 사용한 요청 처리
async def process_with_dynamic_agent(user_request: str):
    """Dynamic Agent로 요청 처리"""
    try:
        # agent_factory에서 동적 에이전트 생성
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'agent'))
        from agent_factory import create_dynamic_agent
        
        # 1. 요청 분석 및 에이전트 생성
        agent, tool_names, routing_info = await create_dynamic_agent(user_request)
        
        print(f"🎯 선택된 도구: {', '.join(tool_names)}")
        print(f"📍 컨텍스트: {', '.join(routing_info.get('contexts', []))}")
        
        # 2. 에이전트 실행
        inputs = {"messages": [{"role": "user", "content": user_request}]}
        config = {"configurable": {"thread_id": f"streamlit_{datetime.now().timestamp()}"}}
        
        # 스트리밍으로 결과 수집
        final_messages = []
        async for chunk in agent.astream(inputs, config=config, stream_mode="values"):
            if "messages" in chunk:
                final_messages = chunk["messages"]
        
        # 3. 최종 응답 추출
        if final_messages:
            last_message = final_messages[-1]
            response = last_message.content if hasattr(last_message, 'content') else str(last_message)
        else:
            response = "요청을 처리했지만 응답을 생성하지 못했습니다."
        
        return response, routing_info
        
    except Exception as e:
        print(f"❌ Dynamic Agent 오류: {e}")
        import traceback
        traceback.print_exc()
        # 폴백: Basic Agent 사용
        return f"Dynamic Agent 처리 중 오류가 발생했습니다. Basic Agent를 사용해주세요.\n\n오류: {str(e)}", {"contexts": [], "error": str(e)}

# 헤더
st.markdown('<div class="main-header">🤖 AI Supervisor Chat</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Discord, Notion, GitHub, Slack, Jira, Mattermost 등 모든 도구를 자연어로 제어하세요</div>', unsafe_allow_html=True)

# 사이드바 - 도구 정보 및 설정
with st.sidebar:
    st.header("🛠️ 사용 가능한 도구")
    
    # 환경 변수 상태 확인
    env_status = {
        "OpenAI": os.getenv("OPENAI_API_KEY"),
        "Discord": os.getenv("DISCORD_WEBHOOK_URL") or os.getenv("DISCORD_BOT_TOKEN"),
        "Notion": os.getenv("NOTION_TOKEN"),
        "GitHub": os.getenv("GITHUB_TOKEN"),
        "Slack": os.getenv("SLACK_BOT_TOKEN"),
        "Mattermost": os.getenv("MATTERMOST_URL") and os.getenv("MATTERMOST_TOKEN"),
        "Jira": os.getenv("JIRA_SERVER") and os.getenv("JIRA_EMAIL") and os.getenv("JIRA_API_TOKEN"),
    }
    
    # 도구별 상태 표시
    for platform, is_configured in env_status.items():
        if is_configured:
            st.markdown(f'<div class="tool-status tool-available">✅ {platform} - 활성화</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="tool-status tool-unavailable">❌ {platform} - 비활성화</div>', unsafe_allow_html=True)
    
    # 설정 안내
    if not all(env_status.values()):
        with st.expander("⚙️ 환경 변수 설정 방법", expanded=False):
            st.markdown("""
            **비활성화된 도구를 사용하려면 `.env` 파일에 API 키를 추가하세요:**
            
            **Notion:**
            1. [Notion Integrations](https://www.notion.so/my-integrations) 접속
            2. New integration 생성
            3. Internal Integration Token 복사
            4. `.env`에 `NOTION_TOKEN=secret_xxx` 추가
            
            **GitHub:**
            1. [GitHub Settings → Tokens](https://github.com/settings/tokens) 접속
            2. Generate new token (classic) 클릭
            3. `repo` 권한 선택 후 생성
            4. `.env`에 `GITHUB_TOKEN=ghp_xxx` 추가
            
            **Slack:**
            1. [Slack API Apps](https://api.slack.com/apps) 접속
            2. Create New App
            3. Bot Token Scopes 설정
            4. `.env`에 `SLACK_BOT_TOKEN=xoxb-xxx` 추가
            
            **설정 후 Agent 재시작 버튼을 눌러주세요!**
            """)
    
    st.divider()
    
    # Agent 타입 선택 추가
    st.header("🤖 Agent 타입")
    
    agent_type = st.radio(
        "사용할 Agent 선택:",
        ["Basic Agent (안정)", "Dynamic Agent (실험적)"],
        index=0 if st.session_state.agent_type == "basic" else 1,
        help="Dynamic Agent는 요청을 분석하여 필요한 도구를 자동으로 선택합니다"
    )
    
    if agent_type == "Dynamic Agent (실험적)":
        st.session_state.agent_type = "dynamic"
        st.info("""
        **Dynamic Agent**
        - 요청을 자동으로 분석
        - 필요한 도구를 동적으로 선택
        - 복잡한 멀티스텝 작업 지원
        - ⚠️ 실험적 기능
        """)
    else:
        st.session_state.agent_type = "basic"
        st.info("""
        **Basic Agent (권장)**
        - 모든 도구에 접근
        - 안정적인 동작
        - 단순/복잡한 모든 작업 처리
        """)
    
    st.divider()
    
    # 도구 카테고리별 설명
    with st.expander("📁 Discord Tools", expanded=False):
        st.markdown("""
        - `discord_send_message`: 메시지 전송
        - `discord_get_messages`: 최근 메시지 조회
        
        **예시:** "Discord에 '배포 완료' 메시지 보내줘"
        """)
    
    with st.expander("📁 Notion Tools", expanded=False):
        st.markdown("""
        - `notion_search`: 페이지/DB 검색
        - `notion_create_page`: 새 페이지 생성
        - `notion_append_block`: 내용 추가
        - `notion_get_page`: 페이지 정보 조회
        
        **예시:** "Notion에서 '회의록' 검색해줘"
        """)
    
    with st.expander("📁 GitHub Tools", expanded=False):
        st.markdown("""
        - `github_create_issue`: 이슈 생성
        - `github_list_issues`: 이슈 목록 조회
        - `github_get_repo_info`: 레포 정보 조회
        
        **예시:** "GitHub에 버그 리포트 이슈 만들어줘"
        """)
    
    with st.expander("📁 Slack Tools", expanded=False):
        st.markdown("""
        - `slack_post_message`: 메시지 전송
        - `slack_list_channels`: 채널 목록 조회
        
        **예시:** "Slack #dev 채널에 알림 보내줘"
        """)
    
    with st.expander("📁 Jira Tools", expanded=False):
        st.markdown("""
        - `jira_create_issue`: 이슈 생성
        - `jira_search_issues`: JQL 검색
        - `jira_update_issue`: 이슈 업데이트
        - `jira_add_comment`: 댓글 추가
        
        **예시:** "Jira에 '버그 수정' 태스크 만들어줘"
        """)
    
    with st.expander("📁 Mattermost Tools", expanded=False):
        st.markdown("""
        - `send_mattermost_message`: 메시지 전송
        - `read_mattermost_channel`: 채널 메시지 읽기
        - `list_mattermost_channels`: 채널 목록 조회
        
        **예시:** "Mattermost 채널에 '완료' 메시지 보내줘"
        """)
    
    st.divider()
    
    # 통계 정보
    st.header("📊 세션 통계")
    
    col1, col2 = st.columns(2)
    with col1:
        st.metric("총 메시지", st.session_state.message_count)
    with col2:
        if "init_time" in st.session_state:
            uptime = datetime.now() - st.session_state.init_time
            st.metric("세션 시간", f"{uptime.seconds // 60}분")
    
    st.divider()
    
    # 제어 버튼
    st.header("⚙️ 제어")
    
    if st.button("🗑️ 대화 초기화", use_container_width=True):
        st.session_state.messages = []
        st.session_state.message_count = 0
        st.rerun()
    
    if st.button("🔄 Agent 재시작", use_container_width=True):
        try:
            st.session_state.agent = SupervisorAgent()
            st.session_state.agent_ready = True
            st.success("✅ Agent 재시작 완료")
        except Exception as e:
            st.error(f"❌ 재시작 실패: {str(e)}")
    
    st.divider()
    
    # Quick Actions
    st.header("⚡ 빠른 작업")
    
    quick_actions = {
        "도구 목록 보기": "사용 가능한 도구 목록을 보여줘",
        "Discord 메시지": "Discord에 'Hello' 메시지 보내줘",
        "GitHub 이슈 생성": "GitHub에 이슈를 만들어줘",
        "워크플로우 제안": "GitHub 이슈를 만들고 Slack으로 알림 보내는 방법을 알려줘",
    }
    
    for action_name, action_prompt in quick_actions.items():
        if st.button(action_name, use_container_width=True):
            # 빠른 작업 프롬프트를 입력창에 설정
            st.session_state.quick_action = action_prompt
            st.rerun()

# 메인 채팅 영역
chat_container = st.container()

with chat_container:
    # 초기 안내 메시지 (채팅이 비어있을 때)
    if len(st.session_state.messages) == 0:
        st.info("""
        👋 **안녕하세요! AI Supervisor입니다.**
        
        저는 여러 플랫폼의 도구를 자연어로 제어할 수 있습니다:
        
        - 📨 **메시징**: Discord, Slack, Mattermost로 메시지 전송
        - 📝 **문서 관리**: Notion 페이지 생성 및 관리
        - 🐙 **개발 도구**: GitHub 이슈/PR, Jira 태스크 관리
        - 🔄 **워크플로우**: 여러 도구를 조합한 복합 작업
        
        💡 **사용 팁:**
        - 자연어로 편하게 요청하세요
        - "어떤 도구를 사용할 수 있어?"라고 물어보세요
        - 복잡한 작업도 한 번에 요청할 수 있습니다
        
        궁금한 것이 있으시면 언제든지 물어보세요! 😊
        """)
        
        # 예시 프롬프트
        st.markdown("### 💬 예시 프롬프트")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            <div class="example-box">
            <b>🔧 단일 작업</b><br>
            • "Discord에 배포 완료 메시지 보내줘"<br>
            • "GitHub의 owner/repo 정보 보여줘"<br>
            • "Jira에서 open 상태 이슈 검색해줘"
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            st.markdown("""
            <div class="example-box">
            <b>🔄 복합 작업</b><br>
            • "GitHub 이슈를 만들고 Slack으로 알려줘"<br>
            • "Notion 페이지를 만들고 Discord로 공유해줘"<br>
            • "Jira 이슈를 생성하고 Mattermost로 알려줘"
            </div>
            """, unsafe_allow_html=True)
    
    # 기존 메시지 표시
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "timestamp" in message:
                st.caption(message["timestamp"])

# 사용자 입력
# 빠른 작업이 선택되었는지 확인
if "quick_action" in st.session_state:
    prompt = st.session_state.quick_action
    del st.session_state.quick_action
else:
    prompt = st.chat_input(
        "무엇을 도와드릴까요? (예: Discord에 메시지 보내줘)", 
        disabled=not st.session_state.get("agent_ready", False)
    )

if prompt:
    # 메시지 카운트 증가
    st.session_state.message_count += 1
    
    # 사용자 메시지 추가
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state.messages.append({
        "role": "user", 
        "content": prompt,
        "timestamp": timestamp
    })
    
    with st.chat_message("user"):
        st.markdown(prompt)
        st.caption(timestamp)
    
    # AI 응답 생성
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        status_placeholder = st.empty()
        
        try:
            # 처리 중 상태 표시
            with status_placeholder:
                with st.status("🤔 요청 처리 중...", expanded=True) as status:
                    if st.session_state.agent_type == "dynamic":
                        st.write("🧠 요청 분석 중...")
                        st.write("🔧 필요한 도구 선택 중...")
                        
                        # Dynamic Agent 사용
                        try:
                            response, routing_info = run_async(process_with_dynamic_agent(prompt))
                            
                            # 라우팅 정보 표시
                            if routing_info.get("contexts"):
                                st.write(f"✅ 사용된 컨텍스트: {', '.join(routing_info['contexts'])}")
                        except Exception as dynamic_error:
                            st.warning(f"Dynamic Agent 오류 발생, Basic Agent로 전환합니다: {str(dynamic_error)}")
                            # 폴백: Basic Agent 사용
                            st.session_state.agent_type = "basic"
                            response = st.session_state.agent.run(prompt)
                        
                    else:
                        st.write("AI가 요청을 분석하고 있습니다...")
                        
                        # Basic Agent 사용
                        response = st.session_state.agent.run(prompt)
                    
                    status.update(label="✅ 완료!", state="complete", expanded=False)
            
            # 상태 메시지 제거
            status_placeholder.empty()
            
            # 응답 표시
            message_placeholder.markdown(response)
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            
            # 응답 저장
            st.session_state.messages.append({
                "role": "assistant", 
                "content": response,
                "timestamp": timestamp
            })
            
            st.caption(timestamp)
            
        except Exception as e:
            status_placeholder.empty()
            
            error_msg = f"❌ 오류가 발생했습니다: {str(e)}"
            error_details = traceback.format_exc()
            
            # 에러 메시지 표시
            message_placeholder.markdown(error_msg)
            
            # 상세 에러 정보 (접을 수 있게)
            with st.expander("상세 오류 정보 (디버깅용)"):
                st.code(error_details)
            
            timestamp = datetime.now().strftime("%H:%M:%S")
            st.session_state.messages.append({
                "role": "assistant", 
                "content": error_msg,
                "timestamp": timestamp
            })
            
            st.caption(timestamp)
            
            # 문제 해결 제안
            st.info("""
            💡 **문제 해결 방법:**
            
            1. `.env` 파일에 필요한 환경 변수가 설정되어 있는지 확인하세요
            2. Discord 작업의 경우: `DISCORD_WEBHOOK_URL` 또는 `DISCORD_BOT_TOKEN` 확인
            3. OpenAI API 키가 유효한지 확인하세요
            4. 사이드바에서 각 플랫폼의 활성화 상태를 확인하세요
            5. Agent를 재시작해보세요 (사이드바 → 🔄 Agent 재시작)
            6. Basic Agent로 전환해보세요 (더 안정적)
            """)

# 푸터
st.divider()

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("**🛠️ 통합 플랫폼**")
    st.caption("Discord • Notion • GitHub • Slack • Jira • Mattermost")

with col2:
    st.markdown("**🤖 AI 모델**")
    st.caption("GPT-4 powered by OpenAI")

with col3:
    st.markdown("**📚 문서**")
    st.caption("사이드바에서 도구 정보 확인")

st.markdown("""
<div style='text-align: center; color: #666; font-size: 0.9rem; margin-top: 10px;'>
    💡 <b>Tip:</b> 자연어로 편하게 요청하세요. AI가 알아서 적절한 도구를 선택합니다.
</div>
""", unsafe_allow_html=True)
