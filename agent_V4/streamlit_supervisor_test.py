"""
Multi-Agent Supervisor 테스트 인터페이스
Streamlit 기반 대화형 테스트 도구
"""
import streamlit as st
import asyncio
import logging
from datetime import datetime
import sys
import os

# 프로젝트 경로 추가
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agent.supervisor import run_supervisor, create_supervisor
from tool.tools import get_all_agent_names, get_agent_config
from dotenv import load_dotenv

# 환경 변수 로드
load_dotenv()

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 페이지 설정
st.set_page_config(
    page_title="Multi-Agent Supervisor Test",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 세션 상태 초기화
if "messages" not in st.session_state:
    st.session_state.messages = []

if "supervisor_initialized" not in st.session_state:
    st.session_state.supervisor_initialized = False

# 사이드바 - 시스템 정보
with st.sidebar:
    st.title("🤖 Multi-Agent System")
    st.markdown("---")
    
    # 에이전트 정보
    st.subheader("📋 Available Agents")
    
    agent_names = get_all_agent_names()
    for agent_name in agent_names:
        config = get_agent_config(agent_name)
        with st.expander(f"🔹 {agent_name}"):
            st.write(f"**모델:** {config['model']}")
            st.write(f"**도구 수:** {len(config['tools'])}개")
            st.caption(config['description'][:150] + "...")
    
    st.markdown("---")
    
    # 테스트 예제
    st.subheader("💡 Test Examples")
    
    test_examples = {
        "일상 대화": "안녕하세요! 오늘 날씨가 좋네요.",
        "Notion 조회": "최근 7일간의 Notion 페이지를 조회해주세요.",
        "Jira 티켓 생성": "Jira에 '테스트 작업' 티켓을 생성해주세요.",
        "Slack 메시지 전송": "Slack #general 채널에 '테스트 메시지'를 보내주세요.",
        "복합 작업": "Notion에서 최근 회의록을 조회하고 중요한 내용을 요약해주세요.",
        "워크플로우": "GitHub 이슈를 조회하고, 중요한 것들을 Jira 티켓으로 만들어주세요."
    }
    
    for example_name, example_query in test_examples.items():
        if st.button(example_name, key=f"example_{example_name}"):
            st.session_state.test_query = example_query
    
    st.markdown("---")
    
    # 채팅 초기화
    if st.button("🗑️ Clear Chat History"):
        st.session_state.messages = []
        st.rerun()

# 메인 영역
st.title("🤖 Multi-Agent Supervisor Test Interface")
st.markdown("Multi-Agent 시스템을 테스트하는 대화형 인터페이스입니다.")

# 채팅 기록 표시
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "timestamp" in message:
            st.caption(f"⏰ {message['timestamp']}")

# 사용자 입력
if prompt := st.chat_input("메시지를 입력하세요..."):
    # 사용자 메시지 추가
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state.messages.append({
        "role": "user",
        "content": prompt,
        "timestamp": timestamp
    })
    
    # 사용자 메시지 표시
    with st.chat_message("user"):
        st.markdown(prompt)
        st.caption(f"⏰ {timestamp}")
    
    # AI 응답 생성
    with st.chat_message("assistant"):
        message_placeholder = st.empty()
        status_placeholder = st.empty()
        
        status_placeholder.info("🔄 Supervisor가 작업을 분석하고 있습니다...")
        
        try:
            # Supervisor 실행
            response = asyncio.run(run_supervisor(prompt))
            
            # 응답 표시
            message_placeholder.markdown(response)
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            st.caption(f"⏰ {timestamp}")
            
            status_placeholder.success("✅ 작업이 완료되었습니다!")
            
            # 응답 저장
            st.session_state.messages.append({
                "role": "assistant",
                "content": response,
                "timestamp": timestamp
            })
            
        except Exception as e:
            error_msg = f"❌ 오류 발생: {str(e)}"
            message_placeholder.error(error_msg)
            status_placeholder.error("작업 실행 중 오류가 발생했습니다.")
            logger.error(f"Error in supervisor: {e}", exc_info=True)
            
            # 오류 메시지 저장
            st.session_state.messages.append({
                "role": "assistant",
                "content": error_msg,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })

# 예제 쿼리 처리 (사이드바 버튼에서 선택)
if "test_query" in st.session_state:
    test_query = st.session_state.test_query
    del st.session_state.test_query
    
    # 사용자 메시지 추가
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state.messages.append({
        "role": "user",
        "content": test_query,
        "timestamp": timestamp
    })
    
    st.rerun()

# 하단 정보
st.markdown("---")
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("💬 Total Messages", len(st.session_state.messages))

with col2:
    st.metric("🤖 Active Agents", len(get_all_agent_names()))

with col3:
    if st.session_state.messages:
        last_time = st.session_state.messages[-1].get("timestamp", "N/A")
        st.metric("⏰ Last Activity", last_time)
    else:
        st.metric("⏰ Last Activity", "N/A")

# 시스템 상태
with st.expander("📊 System Status"):
    st.write("**Environment Variables:**")
    env_vars = ["OPENAI_API_KEY", "OPENAI_API_BASE", "NOTION_API_KEY", "JIRA_URL", "GITHUB_TOKEN"]
    for var in env_vars:
        value = os.getenv(var)
        if value:
            st.success(f"✅ {var}: Configured")
        else:
            st.warning(f"⚠️ {var}: Not configured")

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center'>
        <p>🚀 Multi-Agent Supervisor Test Interface v1.0</p>
        <p>Powered by LangGraph + OpenAI GPT-4o</p>
    </div>
    """,
    unsafe_allow_html=True
)
