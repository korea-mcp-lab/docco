# streamlit_app.py
import os
import logging
import streamlit as st
import asyncio
from typing import Annotated, Literal
import uuid

from dotenv import load_dotenv
load_dotenv()

# 기본 로깅 설정
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# ✅ MCP 기반 Dynamic Agent 사용
from agent_factory import create_dynamic_agent
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage
from prompt_router import detect_context

# --- MCP 전용 환경 감지 & UI 상태 표시 제거 ---
# MCP_SERVER_NAMES = ["notion", "github", "slack", "discord"]
# def _get_mcp_server_status(): ...
# ...existing code...

st.set_page_config(page_title="🤖 ReAct AI 에이전트", layout="wide")
st.title("🤖 ReAct AI 에이전트")
st.markdown("에이전트의 사고 과정과 최종 답변을 분리된 카드로 확인합니다.")

# 사이드바 상태(간단 안내로 대체)
with st.sidebar:
    st.header("🔌 도구 상태")
    st.caption("FastMCP 도구를 in-process로 사용합니다. 별도 서버 실행 불필요합니다.")
    
    st.divider()
    st.header("💡 사용 팁")
    st.markdown("""
**GitHub 저장소 분석:**
- ✅ **내 저장소 조회**: `내 저장소 목록 보여줘`
- ✅ **조직 저장소**: `SSAFY-S13P31A404 조직 저장소 보여줘`
- ✅ **공개 검색**: `catchTable 레포지토리 검색`
- ✅ **직접 분석**: `owner/repo README 요약해줘`

**Notion 문서 처리:**
- ✅ `회의록 검색해서 요약하고 디스코드로 전송`
- ✅ `최근 회의록 정리해줘`

**참고:**
- `github_list_my_repos`: GITHUB_API_TOKEN 계정의 저장소 (private 포함)
- `github_list_org_repos`: 특정 조직의 저장소 (권한 있는 경우 private 포함)
- `github_search_repo`: 전체 GitHub 공개 저장소 검색
    """)

# 세션 상태 초기화 (메시지 / 메모리 / 스레드)
if "messages" not in st.session_state:
    st.session_state.messages = []
if "checkpointer" not in st.session_state:
    st.session_state.checkpointer = MemorySaver()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

# ✨ 개선된 UI 렌더링 루프
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.markdown(message["content"])
        else: # assistant 역할일 때
            # 라우팅 정보 표시
            if "routing" in message:
                routing = message["routing"]
                st.info(
                    f"🎯 **감지된 Context**: `{routing['context']}`\n\n"
                    f"🔗 **연결된 MCP 서버**: {', '.join(routing['servers']) if routing['servers'] else '없음 (일반 대화)'}"
                )
            
            # 사고 과정은 접혀있는 expander에 표시
            with st.expander("🤔 에이전트의 ReAct 과정 보기"):
                st.markdown(message.get("thoughts", ""), unsafe_allow_html=True)
            # 최종 답변은 success 카드에 표시
            st.success(f"**✅ 최종 답변**\n\n{message.get('answer', '')}")

# --- 3. 사용자 입력 및 분리된 카드 시각화 ---

async def run_agent_and_display(message_history, last_user_input: str):
    """
    MCP 기반 동적 에이전트를 생성하고, ReAct 과정과 최종 답변을 스트리밍으로 UI에 표시
    """
    thought_process_md = ""
    final_answer = ""
    routing_info = {}
    saved_files = []  # 저장된 파일 경로 추적
    tool_results = {}  # 모든 도구 실행 결과 추적

    with st.chat_message("assistant"):
        # 컨텍스트 감지 미리보기
        detected_context = detect_context(last_user_input)
        context_placeholder = st.empty()
        context_str = ", ".join(detected_context) if isinstance(detected_context, list) else detected_context
        context_placeholder.info(f"🔍 컨텍스트 분석 중... (예상: `{context_str}`)")
        
        expander = st.expander("🤔 에이전트의 ReAct 과정 보기", expanded=True)
        answer_placeholder = st.empty()
        answer_placeholder.info("✅ 최종 답변을 생성 중입니다...")

    # In-process 에이전트 생성
    client = None
    try:
        agent, client, routing_info = await create_dynamic_agent(
            last_user_input,
            checkpointer=st.session_state.checkpointer,
            thread_id=st.session_state.thread_id
        )

        contexts_display = routing_info.get("contexts", [routing_info["context"]])
        context_placeholder.info(
            f"🎯 **감지된 Context**: `{', '.join(contexts_display)}`\n\n"
            f"🧰 **사용 모드**: in-process 도구"
        )

        # ✅ create_agent의 올바른 입력 형식
        # message_history를 LangChain 메시지에서 dict 리스트로 변환
        history_dicts = []
        for msg in message_history:
            if hasattr(msg, 'type'):
                history_dicts.append({
                    "role": "user" if msg.type == "human" else "assistant",
                    "content": msg.content
                })
        
        inputs = {"messages": history_dicts}
        # ✅ recursion_limit 추가
        config = {
            "configurable": {"thread_id": st.session_state.thread_id},
            "recursion_limit": 50  # 기본 25 → 50으로 증가
        }

        # ✅ graph.stream 사용
        tool_call_count = 0  # 도구 호출 횟수 추적
        max_tool_calls = 40  # 최대 도구 호출 제한
        
        async for chunk in agent.astream(inputs, config=config, stream_mode="updates"):
            # agent 노드의 출력 처리
            if "agent" in chunk:
                messages = chunk["agent"].get("messages", [])
                for msg in messages:
                    if hasattr(msg, "tool_calls") and msg.tool_calls:
                        tool_call_count += len(msg.tool_calls)
                        
                        # ✅ 도구 호출 횟수 제한
                        if tool_call_count > max_tool_calls:
                            st.warning(f"⚠️ 도구 호출이 {max_tool_calls}회를 초과했습니다. 작업을 중단합니다.")
                            final_answer = f"⚠️ 도구 호출이 너무 많아 작업을 중단했습니다.\n\n지금까지 실행된 도구: {tool_call_count}회\n\n현재까지의 결과를 확인해주세요."
                            break
                        
                        for tool_call in msg.tool_calls:
                            thought_process_md += (
                                f"**🤔 생각:** `{tool_call['name']}` 도구가 필요합니다.\n\n"
                                f"**📋 인자:** `{tool_call['args']}`\n\n"
                                f"**⚡ 행동:** `{tool_call['name']}` 실행 중...\n\n---\n"
                            )
                            expander.markdown(thought_process_md, unsafe_allow_html=True)
                    elif hasattr(msg, "content") and msg.content:
                        final_answer = msg.content
            
            # tools 노드의 출력 처리
            if "tools" in chunk:
                messages = chunk["tools"].get("messages", [])
                for msg in messages:
                    # 도구 실행 결과 파싱
                    tool_name = msg.name if hasattr(msg, 'name') else 'tool'
                    tool_result = msg.content if hasattr(msg, 'content') else str(msg)
                    
                    # 결과 저장
                    tool_results[tool_name] = tool_result
                    
                    # save_markdown_file 결과 추적
                    if tool_name == "save_markdown_file":
                        try:
                            import json
                            result_data = json.loads(tool_result) if isinstance(tool_result, str) else tool_result
                            if isinstance(result_data, dict):
                                if result_data.get("success") and result_data.get("saved_path"):
                                    saved_files.append(result_data)
                            elif isinstance(result_data, str) and "saved_path" in result_data:
                                # 문자열로 반환된 경우 파싱 시도
                                saved_files.append({"saved_path": result_data, "success": True})
                        except:
                            pass
                    
                    thought_process_md += (
                        f"**👁️ 관찰:** `{tool_name}` 실행 결과\n\n"
                        f"```\n{tool_result}\n```\n\n---\n"
                    )
                    expander.markdown(thought_process_md, unsafe_allow_html=True)

        # ✅ 최종 답변 생성 로직 개선
        if not final_answer or final_answer.strip() == "":
            # Agent가 최종 응답을 생성하지 못한 경우, 도구 결과를 기반으로 자동 생성
            final_answer = "✅ 작업이 완료되었습니다.\n\n"
            
            # GitHub 검색 결과
            if "github_search_repo" in tool_results:
                try:
                    import json
                    search_data = json.loads(tool_results["github_search_repo"]) if isinstance(tool_results["github_search_repo"], str) else tool_results["github_search_repo"]
                    if isinstance(search_data, dict):
                        if search_data.get("error"):
                            final_answer += f"❌ **GitHub 검색 오류:** {search_data['error']}\n\n"
                        elif search_data.get("results"):
                            results = search_data["results"]
                            final_answer += f"🔍 **검색된 저장소:** {len(results)}개\n\n"
                            for r in results[:3]:
                                final_answer += f"   - **{r['full_name']}** ⭐ {r['stars']}\n"
                                final_answer += f"     {r.get('description', '설명 없음')}\n"
                                final_answer += f"     URL: {r['url']}\n\n"
                            final_answer += "위 저장소 중 하나를 선택하여 다시 요청해주세요.\n\n"
                except:
                    pass
            
            # GitHub README 결과
            if "github_readme_tool" in tool_results:
                try:
                    import json
                    readme_data = json.loads(tool_results["github_readme_tool"]) if isinstance(tool_results["github_readme_tool"], str) else tool_results["github_readme_tool"]
                    if isinstance(readme_data, dict):
                        if readme_data.get("error"):
                            final_answer += f"❌ **GitHub README 오류:** {readme_data['error']}\n\n"
                            final_answer += "💡 **해결 방법:** 저장소 이름을 'owner/repo' 형식으로 입력해주세요. 예: 'facebook/react'\n\n"
                        else:
                            repo = readme_data.get("repo", "알 수 없음")
                            readme_preview = readme_data.get("readme", "")[:500]
                            final_answer += f"📄 **README ({repo}):**\n```\n{readme_preview}...\n```\n\n"
                except:
                    pass
            
            # Notion 검색 결과
            if "notion_search" in tool_results:
                try:
                    import json
                    search_data = json.loads(tool_results["notion_search"]) if isinstance(tool_results["notion_search"], str) else tool_results["notion_search"]
                    if isinstance(search_data, dict) and "results" in search_data:
                        results = search_data["results"]
                        if results:
                            final_answer += f"📄 **검색된 문서:** {len(results)}개\n"
                            for r in results[:3]:
                                final_answer += f"   - {r.get('title', '제목없음')}\n"
                            final_answer += "\n"
                except:
                    pass
            
            # 페이지 내용 조회 결과
            if "notion_get_page_content" in tool_results:
                try:
                    import json
                    page_data = json.loads(tool_results["notion_get_page_content"]) if isinstance(tool_results["notion_get_page_content"], str) else tool_results["notion_get_page_content"]
                    if isinstance(page_data, dict):
                        title = page_data.get("title", "문서")
                        text_preview = page_data.get("text", "")[:200]
                        final_answer += f"📖 **처리된 문서:** {title}\n\n"
                        final_answer += f"**내용 미리보기:**\n```\n{text_preview}...\n```\n\n"
                except:
                    pass
            
            # 저장된 파일 정보
            if saved_files:
                final_answer += "💾 **저장된 파일:**\n"
                for file_info in saved_files:
                    final_answer += f"   - `{file_info.get('saved_path', '알 수 없음')}`\n"
                    if file_info.get("preview"):
                        preview = file_info["preview"][:300]
                        final_answer += f"\n**요약 미리보기:**\n```\n{preview}...\n```\n"
                final_answer += "\n"
            
            # Discord 전송 결과
            if "discord_post_tool" in tool_results:
                try:
                    import json
                    discord_data = json.loads(tool_results["discord_post_tool"]) if isinstance(tool_results["discord_post_tool"], str) else tool_results["discord_post_tool"]
                    if isinstance(discord_data, dict) and discord_data.get("ok"):
                        final_answer += "📨 **Discord 전송 완료**\n\n"
                except:
                    pass
            
            # Slack 전송 결과
            if "slack_post_tool" in tool_results:
                try:
                    import json
                    slack_data = json.loads(tool_results["slack_post_tool"]) if isinstance(tool_results["slack_post_tool"], str) else tool_results["slack_post_tool"]
                    if isinstance(slack_data, dict) and slack_data.get("ok"):
                        final_answer += "📨 **Slack 전송 완료**\n\n"
                except:
                    pass
            
            if final_answer == "✅ 작업이 완료되었습니다.\n\n":
                final_answer = "응답을 생성하지 못했습니다. 도구 실행 결과를 확인해주세요."
        
        # 파일 정보를 최종 답변에 추가 (Agent가 답변을 생성한 경우에도)
        elif saved_files and "저장" not in final_answer and "saved" not in final_answer.lower():
            final_answer += "\n\n---\n\n**💾 저장된 파일:**\n"
            for file_info in saved_files:
                final_answer += f"- `{file_info.get('saved_path', '알 수 없음')}`\n"
        
        answer_placeholder.success(f"**✅ 최종 답변**\n\n{final_answer}")

        # 세션 기록 저장
        st.session_state.messages.append({
            "role": "assistant",
            "routing": routing_info,
            "thoughts": thought_process_md,
            "answer": final_answer
        })
    except Exception as e:
        st.error(f"❌ 에이전트 실행 오류: {type(e).__name__}: {str(e)}")
        import traceback
        with st.expander("🔍 상세 오류 정보"):
            st.code(traceback.format_exc())
    finally:
        # ✅ langchain-mcp-adapters 0.1.0: 명시적 cleanup 불필요
        pass

if prompt := st.chat_input("무엇을 도와드릴까요?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 대화 기록을 LangChain 메시지 형식으로 변환
    message_history = []
    for msg in st.session_state.messages:
        if msg["role"] == "user":
            message_history.append(HumanMessage(content=msg["content"]))
        else:
            message_history.append(AIMessage(content=msg.get("answer", "")))

    # ✅ Dynamic Agent 실행 (컨텍스트 감지 및 MCP 연결 내장)
    asyncio.run(run_agent_and_display(message_history, prompt))