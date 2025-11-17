"""FastAPI 요청/응답 스키마 정의."""

from __future__ import annotations

from typing import Optional, List, Dict, TypedDict

from pydantic import BaseModel, Field


class PlanPhasePreview(TypedDict):
    phase: str
    items: List[str]


class PlanPreview(TypedDict, total=False):
    goal: str
    plan_markdown: str
    plan_token: str
    tasks: List[PlanPhasePreview]
    generated_at: str


class ChatRequest(BaseModel):
    """LangGraph 실행을 위한 입력."""

    input: str = Field(..., description="사용자 자연어 입력 또는 명령.")
    workspace: Optional[str] = Field(
        default=None,
        description="워크스페이스 경로를 명시적으로 지정할 때 사용.",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="LangGraph 체크포인트 식별자.",
    )


class FileDiffLine(TypedDict, total=False):
    """Diff 라인 정보."""
    type: str  # 'added', 'removed', 'unchanged'
    content: str


class FileDiffHunk(TypedDict, total=False):
    """Diff hunk 정보."""
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    lines: List[FileDiffLine]


class FileChange(TypedDict, total=False):
    """파일 변경사항 정보."""
    file_path: str
    old_content: str
    new_content: str
    diff: List[FileDiffHunk]


class ChatResponse(BaseModel):
    """LangGraph 실행 결과."""

    output: str = Field(..., description="에이전트 최종 응답.")
    conversation_id: Optional[str] = Field(
        default=None,
        description="다음 호출 시 재사용 가능한 체크포인트 ID.",
    )
    trace_id: Optional[str] = Field(
        default=None,
        description="LangSmith 트레이스를 식별하는 ID.",
    )
    task_results: Optional[List[Dict[str, str]]] = None
    progress_log: Optional[List[str]] = None
    plan_preview: Optional[PlanPreview] = None
    file_changes: Optional[List[FileChange]] = Field(
        default=None,
        description="파일 변경사항 및 diff 정보.",
    )

