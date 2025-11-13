"""LangGraph 상태 정의."""

from __future__ import annotations

from typing import Dict, List, Optional, TypedDict

from langchain_core.messages import BaseMessage


class DoccoState(TypedDict, total=False):
    """DocCo LangGraph 전체에서 공유되는 상태."""

    messages: List[BaseMessage]
    user_request: str
    intent: str
    workspace: str
    stack_summary: str
    plan_markdown: str
    plan_structure: Dict[str, List[str]]
    current_phase: str
    task_results: List[Dict[str, str]]
    progress_log: List[str]
    pending_tasks: List[str]
    metadata: Dict[str, str]

