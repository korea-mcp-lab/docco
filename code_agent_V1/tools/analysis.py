"""워크스페이스 분석 및 스택 감지 도구."""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from typing import Iterable, List

from langchain_core.tools import BaseTool, tool

IGNORED_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".gitignore"}
KNOWN_PACKAGE_MANAGERS = {
    "package.json": "node",
    "requirements.txt": "python",
    "pyproject.toml": "python",
    "Pipfile": "python",
    "composer.json": "php",
    "go.mod": "go",
}
FRAMEWORK_HINTS = {
    "react": {"package.json"},
    "vue": {"package.json"},
    "next.js": {"package.json"},
    "django": {"manage.py", "requirements.txt", "pyproject.toml"},
    "flask": {"requirements.txt", "pyproject.toml"},
    "fastapi": {"requirements.txt", "pyproject.toml"},
    "svelte": {"package.json"},
    "angular": {"package.json"},
}
FILE_EXTENSION_MAP = {
    ".tsx": "react",
    ".jsx": "react",
    ".vue": "vue",
    ".svelte": "svelte",
    ".py": "python",
    ".ts": "typescript",
    ".js": "javascript",
    ".go": "go",
    ".php": "php",
}


def create_analysis_tools(workspace_root: Path) -> List[BaseTool]:
    """워크스페이스 구조와 기술 스택을 분석하는 도구를 생성한다."""

    root = workspace_root.resolve()

    @tool("scan_workspace_overview")
    def scan_workspace_overview(max_depth: int = 2, max_entries: int = 120) -> str:
        """프로젝트의 주요 디렉터리/파일 구조를 깊이 우선으로 요약한다."""

        entries: List[str] = []
        base_len = len(str(root))
        for current_root, dirs, files in os.walk(root):
            rel_root = current_root[base_len:].lstrip("/\\") or "."
            depth = rel_root.count("/") + rel_root.count("\\")
            if depth > max_depth:
                dirs[:] = []
                continue

            if any(part in IGNORED_DIRS for part in Path(rel_root).parts):
                dirs[:] = []
                continue

            indent = "  " * depth
            entries.append(f"{indent}{rel_root}/")

            for name in sorted(files):
                if name.startswith("."):
                    continue
                rel_path = Path(rel_root) / name if rel_root != "." else Path(name)
                entries.append(f"{indent}  {rel_path.as_posix()}")
                if len(entries) >= max_entries:
                    return "\n".join(entries) + "\n..."
        return "\n".join(entries) if entries else "프로젝트가 비어 있습니다."

    @tool("detect_workspace_stack")
    def detect_workspace_stack() -> str:
        """파일/구성 요소를 기반으로 추측한 기술 스택을 반환한다."""

        files = list(_iter_workspace_files(root))
        if not files:
            return "워크스페이스에 파일이 거의 없습니다."

        by_ext = Counter(Path(path).suffix.lower() for path in files if Path(path).suffix)
        package_managers = [name for name in KNOWN_PACKAGE_MANAGERS if (root / name).exists()]

        framework_scores = Counter()
        for framework, hints in FRAMEWORK_HINTS.items():
            hits = sum(1 for hint in hints if (root / hint).exists())
            if hits:
                framework_scores[framework] += hits

        for path in files:
            ext = Path(path).suffix.lower()
            if ext in FILE_EXTENSION_MAP:
                framework_scores[FILE_EXTENSION_MAP[ext]] += 0.5

        summary_lines = ["# 프로젝트 스택 추정"]
        summary_lines.append("## 파일 확장자 통계")
        summary_lines.extend(
            f"- {ext or '[확장자 없음]'}: {count}개" for ext, count in by_ext.most_common(8)
        )

        summary_lines.append("\n## 패키지 매니저/환경 파일")
        if package_managers:
            summary_lines.extend(f"- {name}" for name in package_managers)
        else:
            summary_lines.append("- 특이한 환경 파일을 찾지 못했습니다.")

        summary_lines.append("\n## 프레임워크 후보")
        if framework_scores:
            summary_lines.extend(
                f"- {framework}: 점수 {score:.1f}" for framework, score in framework_scores.most_common()
            )
        else:
            summary_lines.append("- 명확한 프레임워크 단서를 찾지 못했습니다.")

        return "\n".join(summary_lines)

    @tool("preview_file_head")
    def preview_file_head(relative_path: str, max_lines: int = 120) -> str:
        """지정한 파일을 요약해 한 줄 정도를를 미리보기로 반환한다."""

        target = (root / relative_path).resolve()
        if not target.exists():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {relative_path}")
        if not target.is_file():
            raise IsADirectoryError(f"파일이 아닌 경로입니다: {relative_path}")

        lines = target.read_text(encoding="utf-8").splitlines()[: max(1, max_lines)]
        header = f"### {relative_path} (상위 {len(lines)}줄)"
        return "\n".join([header, "```", *lines, "```"])

    return [scan_workspace_overview, detect_workspace_stack, preview_file_head]


def _iter_workspace_files(root: Path) -> Iterable[str]:
    for path in root.rglob("*"):
        if path.is_file() and not any(part in IGNORED_DIRS for part in path.parts):
            yield str(path.relative_to(root).as_posix())
