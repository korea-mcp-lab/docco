"""DocCo 문서(Spec, Plan 등) 전용 도구."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from langchain_core.tools import BaseTool, tool

DOCS_DIR = Path("docs")


def _ensure_docs_dir(workspace_root: Path) -> Path:
    docs_path = workspace_root / DOCS_DIR
    docs_path.mkdir(parents=True, exist_ok=True)
    return docs_path


def create_document_tools(workspace_root: Path) -> List[BaseTool]:
    """DocCo 문서 전용 LangChain Tools 생성."""

    root = workspace_root.resolve()

    @tool("list_project_documents")
    def list_project_documents() -> str:
        """docs 폴더에 존재하는 Markdown 문서를 나열한다."""

        docs_dir = _ensure_docs_dir(root)
        files: Iterable[Path] = docs_dir.glob("*.md")
        entries: List[str] = [
            f"- {path.name}" for path in sorted(files, key=lambda p: p.name.lower())
        ]
        return "\n".join(entries) if entries else "문서가 존재하지 않습니다."

    @tool("read_project_document")
    def read_project_document(filename: str) -> str:
        """docs 폴더 내 특정 Markdown 문서를 읽는다."""

        docs_dir = _ensure_docs_dir(root)
        target = (docs_dir / filename).resolve()
        if not target.exists():
            raise FileNotFoundError(f"문서를 찾을 수 없습니다: {filename}")
        if target.suffix.lower() != ".md":
            raise ValueError("Markdown(.md) 문서만 읽을 수 있습니다.")
        return target.read_text(encoding="utf-8")

    @tool("write_project_document")
    def write_project_document(filename: str, contents: str) -> str:
        """Markdown 문서를 새로 생성하거나 덮어쓴다."""

        docs_dir = _ensure_docs_dir(root)
        target = (docs_dir / filename).resolve()
        if target.suffix.lower() != ".md":
            raise ValueError("Markdown(.md) 문서만 저장할 수 있습니다.")
        target.write_text(contents, encoding="utf-8")
        return f"문서 저장 완료: {filename}"

    return [list_project_documents, read_project_document, write_project_document]

