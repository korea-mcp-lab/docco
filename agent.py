# mvp_agent.py
import os
import asyncio
from typing import Dict, Any

from dotenv import load_dotenv

from langchain.agents import create_agent
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.runnables import RunnableConfig
from langchain.chat_models.base import init_chat_model

from prompt_router import route_prompt
from tools import get_tools_for_context, all_tools as LOCAL_TOOLS

load_dotenv()

def build_agent(tools, system_prompt: str, model=None):
    """
    라우팅 규칙:
        - 회의록/회고록/기술회의: Notion 툴로 수집 → 문서 타입에 맞는 프롬프트로 요약/정리
        - 코드/README: GitHub 툴로 수집 → 요약/리뷰/추천
        - 일상 인사/스몰토크: 도구 없이 자연 응답
        - '공유/전달/포스트' 등의 의도 발견 시: Slack/Discord 툴로 결과 전송
    """
    # 모델이 주어지지 않으면 환경변수로 초기화
    if model is None:
        model_name = os.getenv("OPENAI_MODEL", os.getenv("MODEL_NAME", "gpt-5"))
        model_provider = os.getenv("MODEL_PROVIDER", "openai")
        model = init_chat_model(model_name, model_provider=model_provider)

    agent = create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=MemorySaver()
    )
    return agent

async def arun_once(message: str):
    """
    단건 실행 예시 (in-process FastMCP 도구 사용).
    """
    routing = route_prompt(message)
    context = routing["context"]
    contexts = routing.get("contexts", [context])
    system_prompt = routing["prompt"]

    print(f"🔍 감지된 Context: {contexts}")

    tools = get_tools_for_context(contexts)
    if not tools and LOCAL_TOOLS:
        print(f"🔄 컨텍스트 전용 도구가 없어 전체 로컬 도구({len(LOCAL_TOOLS)}개)로 폴백합니다.")
        tools = LOCAL_TOOLS
    elif not tools:
        print("⚠️ 사용 가능한 도구가 없습니다. 기본 대화 모드로 계속합니다.")

    # init_chat_model 방식으로 생성된 모델 사용
    agent = build_agent(tools, system_prompt=system_prompt)

    print("▶ Query:", message)

    # ✅ create_agent가 반환하는 graph 실행
    inputs = {"messages": [{"role": "user", "content": message}]}
    config = {"configurable": {"thread_id": "1"}}
    
    async for chunk in agent.astream(inputs, config=config, stream_mode="updates"):
        print(f"[CHUNK] {chunk}")