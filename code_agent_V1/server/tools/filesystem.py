"""워크스페이스 파일 입출력 도구."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from langchain_core.tools import BaseTool, tool

# 파일 변경사항 추적을 위한 전역 딕셔너리
_file_changes: Dict[str, Tuple[str, str]] = {}  # {file_path: (old_content, new_content)}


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
            # 변경 전 내용 읽기 (파일이 존재하는 경우)
            # 삭제 추적을 위해 반드시 읽어야 함
            old_content = ""
            if target.exists():
                try:
                    old_content = target.read_text(encoding="utf-8")
                except Exception:
                    # 읽기 실패 시 빈 문자열로 처리
                    old_content = ""
            
            # contents가 None인 경우 빈 문자열로 처리
            new_content = contents if contents is not None else ""
            
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(new_content, encoding="utf-8")
            
            # 변경사항 추적 (빈 contents도 반드시 추적)
            # old_content와 new_content가 같아도 추적 (파일 삭제/생성 추적을 위해)
            file_key = str(target.relative_to(root).as_posix())
            _file_changes[file_key] = (old_content, new_content)
            
            if not old_content and new_content:
                return f"파일 생성 완료: {relative_path}"
            elif old_content and not new_content:
                return f"파일 내용 삭제 완료: {relative_path} (빈 파일로 변경됨)"
            else:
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


def get_file_changes() -> Dict[str, Tuple[str, str]]:
    """파일 변경사항을 반환합니다."""
    return _file_changes.copy()


def clear_file_changes() -> None:
    """파일 변경사항을 초기화합니다."""
    _file_changes.clear()


def generate_diff(old_content: str, new_content: str) -> List[Dict[str, any]]:
    """두 파일 내용의 diff를 생성합니다.
    
    Returns:
        List of diff hunks, each containing:
        - old_start: 시작 라인 번호 (old)
        - old_lines: 변경된 라인 수 (old)
        - new_start: 시작 라인 번호 (new)
        - new_lines: 변경된 라인 수 (new)
        - lines: List of lines with type ('added', 'removed', 'unchanged') and content
    """
    # None이나 빈 문자열 처리
    old_content = old_content if old_content is not None else ""
    new_content = new_content if new_content is not None else ""
    
    # new_content가 빈 문자열이고 old_content에 내용이 있는 경우
    # 모든 라인을 removed로 표시 (파일 삭제 케이스)
    if not new_content and old_content:
        old_lines = old_content.splitlines(keepends=True)
        if not old_lines:
            # old_content가 한 줄짜리 파일이거나 개행이 없는 경우
            # splitlines(keepends=True)가 빈 리스트를 반환할 수 있음
            return [{
                'old_start': 1,
                'old_lines': 1,
                'new_start': 1,
                'new_lines': 0,
                'lines': [{'type': 'removed', 'content': old_content if old_content.endswith('\n') else old_content + '\n'}]
            }]
        else:
            # 여러 라인을 가진 파일이 삭제된 경우
            return [{
                'old_start': 1,
                'old_lines': len(old_lines),
                'new_start': 1,
                'new_lines': 0,
                'lines': [{'type': 'removed', 'content': line if line.endswith('\n') else line + '\n'} for line in old_lines]
            }]
    
    old_lines = old_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)
    
    # difflib.SequenceMatcher를 사용하여 더 정확한 diff 생성
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines)
    
    hunks = []
    current_hunk_lines = []
    old_start = 0
    new_start = 0
    old_line_count = 0
    new_line_count = 0
    
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            # 변경 없음 - context 라인
            for i in range(i1, i2):
                current_hunk_lines.append({
                    'type': 'unchanged',
                    'content': old_lines[i] if old_lines[i].endswith('\n') else old_lines[i] + '\n'
                })
                old_start = i + 1
                new_start = j1 + (i - i1) + 1
                old_line_count += 1
                new_line_count += 1
        elif tag == 'delete':
            # 삭제된 라인
            for i in range(i1, i2):
                if not current_hunk_lines or current_hunk_lines[-1]['type'] != 'removed':
                    # 새 hunk 시작
                    if current_hunk_lines:
                        hunks.append({
                            'old_start': old_start - old_line_count + 1,
                            'old_lines': old_line_count,
                            'new_start': new_start - new_line_count + 1,
                            'new_lines': new_line_count,
                            'lines': current_hunk_lines
                        })
                        current_hunk_lines = []
                        old_line_count = 0
                        new_line_count = 0
                
                current_hunk_lines.append({
                    'type': 'removed',
                    'content': old_lines[i] if old_lines[i].endswith('\n') else old_lines[i] + '\n'
                })
                old_start = i + 1
                old_line_count += 1
        elif tag == 'insert':
            # 추가된 라인
            for j in range(j1, j2):
                if not current_hunk_lines or current_hunk_lines[-1]['type'] != 'added':
                    # 새 hunk 시작
                    if current_hunk_lines:
                        hunks.append({
                            'old_start': old_start - old_line_count + 1,
                            'old_lines': old_line_count,
                            'new_start': new_start - new_line_count + 1,
                            'new_lines': new_line_count,
                            'lines': current_hunk_lines
                        })
                        current_hunk_lines = []
                        old_line_count = 0
                        new_line_count = 0
                
                current_hunk_lines.append({
                    'type': 'added',
                    'content': new_lines[j] if new_lines[j].endswith('\n') else new_lines[j] + '\n'
                })
                new_start = j + 1
                new_line_count += 1
        elif tag == 'replace':
            # 교체된 라인 (삭제 + 추가)
            for i in range(i1, i2):
                if not current_hunk_lines or current_hunk_lines[-1]['type'] not in ('removed', 'unchanged'):
                    if current_hunk_lines:
                        hunks.append({
                            'old_start': old_start - old_line_count + 1,
                            'old_lines': old_line_count,
                            'new_start': new_start - new_line_count + 1,
                            'new_lines': new_line_count,
                            'lines': current_hunk_lines
                        })
                        current_hunk_lines = []
                        old_line_count = 0
                        new_line_count = 0
                
                current_hunk_lines.append({
                    'type': 'removed',
                    'content': old_lines[i] if old_lines[i].endswith('\n') else old_lines[i] + '\n'
                })
                old_start = i + 1
                old_line_count += 1
            
            for j in range(j1, j2):
                current_hunk_lines.append({
                    'type': 'added',
                    'content': new_lines[j] if new_lines[j].endswith('\n') else new_lines[j] + '\n'
                })
                new_start = j + 1
                new_line_count += 1
    
    # 마지막 hunk 추가
    if current_hunk_lines:
        hunks.append({
            'old_start': old_start - old_line_count + 1 if old_line_count > 0 else 1,
            'old_lines': old_line_count,
            'new_start': new_start - new_line_count + 1 if new_line_count > 0 else 1,
            'new_lines': new_line_count,
            'lines': current_hunk_lines
        })
    
    # 빈 diff인 경우 전체를 unchanged로 표시
    if not hunks and old_content == new_content:
        hunks.append({
            'old_start': 1,
            'old_lines': len(old_lines),
            'new_start': 1,
            'new_lines': len(new_lines),
            'lines': [{'type': 'unchanged', 'content': line} for line in old_lines]
        })
    elif not hunks:
        # 완전히 다른 경우
        if old_lines:
            hunks.append({
                'old_start': 1,
                'old_lines': len(old_lines),
                'new_start': 1,
                'new_lines': 0,
                'lines': [{'type': 'removed', 'content': line} for line in old_lines]
            })
        if new_lines:
            start_line = len(old_lines) + 1 if old_lines else 1
            hunks.append({
                'old_start': start_line,
                'old_lines': 0,
                'new_start': 1,
                'new_lines': len(new_lines),
                'lines': [{'type': 'added', 'content': line} for line in new_lines]
            })
    
    return hunks

