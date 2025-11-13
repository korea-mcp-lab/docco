"""LangGraph에서 사용할 도구 모음."""

from __future__ import annotations

from typing import List

from langchain_core.tools import BaseTool

from pathlib import Path

from server.tools.documents import create_document_tools
from server.tools.filesystem import create_filesystem_tools
from server.tools.project_generator import create_project_generator_tool
from server.tools.analysis import create_analysis_tools


def build_workspace_tools(workspace_root: Path) -> List[BaseTool]:
    """워크스페이스 범용 도구 묶음을 초기화한다."""

    root = workspace_root.resolve()
    filesystem_tools = create_filesystem_tools(root)
    document_tools = create_document_tools(root)
    analysis_tools = create_analysis_tools(root)
    project_tools = create_project_generator_tool(root)
    return [
        *filesystem_tools,
        *document_tools,
        *analysis_tools,
        *project_tools,
    ]

