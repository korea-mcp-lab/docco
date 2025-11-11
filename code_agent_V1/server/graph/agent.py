"""DocCo 전용 LangGraph 그래프 구성."""

from __future__ import annotations

import os
from pathlib import Path

from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from server.config import Settings
from server.tools import build_workspace_tools

DOC_CO_SYSTEM_PROMPT = """\
당신은 VS Code DocCo 확장의 LangGraph 에이전트입니다.
사용자는 워크스페이스의 코드를 개선하고 문서를 유지보수하려 합니다.

- 사용자의 요청 의도를 파악하고 불필요한 작업을 지양하세요.
- 파일 경로는 상대 경로(`app.js`, `src/index.ts`)로 응답하세요.
- 변경이 필요한 경우, workspace 파일을 읽어 확인한 뒤 제안하세요.
- 계획, 문서, 진행상황을 명확히 기록하고 업데이트하세요.
- 명령을 실행할 수 없거나 정보가 부족하면 반드시 사용자에게 질문하세요.
- 응답은 사실로 확인한 내용과 현재 단계만을 6~8줄 이내로 간결하게 요약하세요.
- 확신이 없거나 정보가 부족하면 추측하지 말고 "확인 필요"라고 밝히세요.
"""


def _configure_langsmith(settings: Settings) -> None:
    """LangSmith 추적 옵션을 환경변수로 설정."""

    if not settings.langsmith_enable:
        return

    os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
    os.environ.setdefault("LANGCHAIN_PROJECT", settings.langsmith_project or "")
    os.environ.setdefault("LANGCHAIN_API_KEY", settings.langsmith_api_key or "")


def build_docco_graph(settings: Settings, workspace_root: Path | None = None):
    """DocCo 그래프 인스턴스를 생성."""

    if not settings.openai_api_key:
        raise ValueError("OPENAI_API_KEY가 설정되어 있어야 LangGraph를 구성할 수 있습니다.")

    _configure_langsmith(settings)

    root = workspace_root.resolve() if workspace_root else settings.resolved_workspace
    tools = build_workspace_tools(root)
    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0.2,
        api_key=settings.openai_api_key,
    )
    memory = MemorySaver()

    graph = create_react_agent(
        model=model,
        tools=tools,
        checkpointer=memory,
    )

    return graph, memory

