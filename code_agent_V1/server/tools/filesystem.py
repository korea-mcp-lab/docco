"""워크스페이스 파일 입출력 도구."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from langchain_core.tools import BaseTool, tool


def _normalise_path(workspace_root: Path, relative_path: str) -> Path:
    target = (workspace_root / relative_path).resolve()
    if not str(target).startswith(str(workspace_root.resolve())):
        raise PermissionError("워크스페이스 외부 경로에 접근할 수 없습니다.")
    return target


def create_filesystem_tools(workspace_root: Path) -> List[BaseTool]:
    """워크스페이스 파일 입출력에 필요한 LangChain Tools 생성."""

    root = workspace_root.resolve()

    def _format_error(prefix: str, exc: Exception) -> str:
        return f"⚠️ {prefix}: {exc}"

    @tool("read_workspace_file")
    def read_workspace_file(relative_path: str) -> str:
        """워크스페이스 루트 기준 상대 경로 파일을 읽는다."""

        try:
            target = _normalise_path(root, relative_path)
            if not target.exists():
                return f"⚠️ 파일을 찾을 수 없습니다: {relative_path}"
            return target.read_text(encoding="utf-8")
        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"파일을 읽는 중 오류({relative_path})", exc)

    @tool("write_workspace_file")
    def write_workspace_file(relative_path: str, contents: str) -> str:
        """지정한 상대 경로에 문자열 내용을 저장한다."""

        try:
            target = _normalise_path(root, relative_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(contents, encoding="utf-8")
            return f"파일 저장 완료: {relative_path}"
        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"파일을 저장하는 중 오류({relative_path})", exc)

    @tool("list_workspace_files")
    def list_workspace_files(relative_dir: str = ".") -> str:
        """상대 디렉터리 이하 파일 목록을 재귀적으로 나열한다."""

        try:
            target_dir = _normalise_path(root, relative_dir)
            if not target_dir.exists():
                return f"⚠️ 디렉터리를 찾을 수 없습니다: {relative_dir}"
            if not target_dir.is_dir():
                return f"⚠️ 디렉터리가 아닙니다: {relative_dir}"

            files: Iterable[Path] = target_dir.rglob("*")
            paths: List[str] = [
                str(path.relative_to(root).as_posix())
                for path in files
                if path.is_file()
            ]
            if not paths:
                return "(파일이 없습니다)"
            return "\n".join(paths)
        except Exception as exc:  # pylint: disable=broad-except
            return _format_error(f"디렉터리 목록 조회 중 오류({relative_dir})", exc)

    return [read_workspace_file, write_workspace_file, list_workspace_files]

