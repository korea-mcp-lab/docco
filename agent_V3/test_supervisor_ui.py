import streamlit as st
import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv
import logging

# 프로젝트 루트 경로 추가
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 환경 변수 로드
load_dotenv()

from agent.supervisor import run_supervisor

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('supervisor_test.log')
    ]
)

logger = logging.getLogger(__name__)

# Streamlit 페이지 설정
st.set_page_config(
    page_title="Agent Supervisor 테스트",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Agent Supervisor 테스트")
st.markdown("---")

# 세션 상태 초기화
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'logs' not in st.session_state:
    st.session_state.logs = []

# 사이드바 - 미리 정의된 예제 쿼리
st.sidebar.header("📝 예제 쿼리")

example_queries = {
    "Slack → Discord": "슬랙 backend 채널의 내용을 요약해서 디스코드로 전송해주세요.",
    "Slack 요약만": "슬랙 backend 채널의 최근 메시지를 요약해주세요.",
    "Discord 전송": "디스코드에 '테스트 메시지입니다'라고 전송해주세요.",
    "Notion 검색": "Notion에서 'API' 키워드로 검색해주세요.",
    "GitHub 이슈": "GitHub에서 최근 이슈 목록을 가져와주세요.",
    "Jira 작업": "Jira에서 진행 중인 작업을 조회해주세요.",
    "복합 작업": "슬랙 backend 채널 요약하고, GitHub 최근 커밋 정보를 가져온 다음, 두 내용을 합쳐서 디스코드로 전송해주세요."
}

for name, query in example_queries.items():
    if st.sidebar.button(name, key=f"example_{name}"):
        st.session_state.selected_query = query

st.sidebar.markdown("---")
st.sidebar.header("⚙️ 설정")
show_logs = st.sidebar.checkbox("도구 사용 로그 표시", value=True)
clear_history = st.sidebar.button("대화 기록 초기화")

if clear_history:
    st.session_state.chat_history = []
    st.session_state.logs = []
    st.rerun()

# 메인 영역 - 2열 레이아웃
col1, col2 = st.columns([3, 2])

with col1:
    st.header("💬 대화")
    
    # 채팅 기록 표시
    chat_container = st.container()
    with chat_container:
        for entry in st.session_state.chat_history:
            with st.chat_message("user"):
                st.write(entry["query"])
            with st.chat_message("assistant"):
                st.write(entry["response"])
    
    # 사용자 입력
    default_query = st.session_state.get('selected_query', '')
    user_query = st.text_area(
        "쿼리를 입력하세요:",
        value=default_query,
        height=100,
        key="user_input"
    )
    
    if 'selected_query' in st.session_state:
        del st.session_state.selected_query
    
    if st.button("🚀 실행", type="primary", use_container_width=True):
        if user_query.strip():
            with st.spinner("처리 중..."):
                try:
                    # 로그 캡처를 위한 핸들러 설정
                    log_capture = []
                    
                    class StreamlitLogHandler(logging.Handler):
                        def emit(self, record):
                            log_entry = self.format(record)
                            log_capture.append(log_entry)
                    
                    handler = StreamlitLogHandler()
                    handler.setLevel(logging.INFO)
                    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
                    handler.setFormatter(formatter)
                    
                    # 루트 로거에 핸들러 추가
                    root_logger = logging.getLogger()
                    root_logger.addHandler(handler)
                    
                    # Supervisor 실행
                    response = asyncio.run(run_supervisor(user_query))
                    
                    # 핸들러 제거
                    root_logger.removeHandler(handler)
                    
                    # 결과 저장
                    st.session_state.chat_history.append({
                        "query": user_query,
                        "response": response
                    })
                    st.session_state.logs = log_capture
                    
                    st.success("✅ 완료!")
                    st.rerun()
                    
                except Exception as e:
                    st.error(f"❌ 오류 발생: {str(e)}")
                    logger.error(f"Error processing query: {str(e)}", exc_info=True)
        else:
            st.warning("⚠️ 쿼리를 입력해주세요.")

with col2:
    if show_logs and st.session_state.logs:
        st.header("🔍 도구 사용 로그")
        
        # 로그 필터링 옵션
        log_filter = st.selectbox(
            "로그 필터:",
            ["전체", "Agent", "Tools", "Router", "Supervisor"]
        )
        
        log_container = st.container()
        with log_container:
            filtered_logs = st.session_state.logs
            if log_filter != "전체":
                filtered_logs = [log for log in st.session_state.logs if f"[{log_filter}]" in log]
            
            for log in filtered_logs:
                if "[Agent]" in log:
                    st.info(log)
                elif "[Tools]" in log:
                    st.success(log)
                elif "[Router]" in log:
                    st.warning(log)
                elif "[Supervisor]" in log:
                    st.markdown(f"**{log}**")
                else:
                    st.text(log)
        
        # 로그 다운로드
        if st.button("📥 로그 다운로드"):
            log_text = "\n".join(st.session_state.logs)
            st.download_button(
                label="다운로드",
                data=log_text,
                file_name="supervisor_logs.txt",
                mime="text/plain"
            )
    elif show_logs:
        st.header("🔍 도구 사용 로그")
        st.info("쿼리를 실행하면 로그가 여기에 표시됩니다.")

# 하단 정보
st.markdown("---")
st.markdown("""
### 📖 사용 가능한 도구
- **Slack**: 채널 메시지 조회, 요약
- **Discord**: 메시지 전송
- **Notion**: 페이지 검색, 내용 조회
- **GitHub**: 리포지토리 정보, 이슈, 커밋 조회
- **Jira**: 이슈 조회, 생성

### 💡 팁
- 복합적인 작업도 한 번에 요청할 수 있습니다
- 왼쪽의 예제 쿼리를 활용해보세요
- 로그를 통해 어떤 도구가 사용되는지 확인하세요
""")
