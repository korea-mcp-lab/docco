"""서버 전역 설정 정의."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """서버 동작에 필요한 환경 설정."""

    openai_api_key: Optional[str]
    openai_base_url: Optional[str]
    workspace_root: Path
    langsmith_project: Optional[str]
    langsmith_api_key: Optional[str]
    langsmith_enable: bool = False

    @property
    def resolved_workspace(self) -> Path:
        """절대 경로로 워크스페이스 위치를 반환."""
        return self.workspace_root.expanduser().resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """환경 변수 기반 설정 인스턴스 생성."""

    workspace_env = Path(os.getenv("WORKSPACE_ROOT", Path.cwd()))
    langsmith_project = os.getenv("LANGSMITH_PROJECT")
    langsmith_api_key = os.getenv("LANGSMITH_API_KEY")
    enable_langsmith = bool(langsmith_project and langsmith_api_key)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_base_url=os.getenv("OPENAI_BASE_URL"),
        workspace_root=workspace_env,
        langsmith_project=langsmith_project,
        langsmith_api_key=langsmith_api_key,
        langsmith_enable=enable_langsmith,
    )

