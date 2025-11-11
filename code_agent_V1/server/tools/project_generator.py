"""워크스페이스 템플릿 생성 도구."""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent
from typing import Dict, List, Tuple

from langchain_core.tools import BaseTool, tool


class TemplateType:
    HTML = "html_css"
    PYTHON = "python_script"
    REACT = "react"


TEMPLATE_KEYWORDS: Dict[str, Dict[str, List[str]]] = {
    TemplateType.HTML: {
        "mandatory": ["html", "css"],
        "optional": ["vanilla", "static", "landing", "javascript", "webpage"],
    },
    TemplateType.PYTHON: {
        "mandatory": ["python", "파이썬"],
        "optional": ["script", "algorithm", "알고리즘", "cli", "백엔드", "data"],
    },
    TemplateType.REACT: {
        "mandatory": ["react"],
        "optional": ["jsx", "component", "spa", "프론트", "frontend", "vite", "next"],
    },
}


def create_project_generator_tool(workspace_root: Path) -> List[BaseTool]:
    """사용자 요청에 따라 템플릿 프로젝트를 생성하는 LangChain Tool 생성."""

    root = workspace_root.resolve()

    @tool("generate_project_scaffold")
    def generate_project_scaffold(request: str) -> str:
        """사용자 요청을 분석해 빈 워크스페이스에 템플릿 프로젝트를 생성한다."""

        if not request or not request.strip():
            return "요청 내용이 비어 있습니다. 어떤 프로젝트를 만들고 싶은지 설명해주세요."

        if _workspace_has_content(root):
            return (
                "현재 워크스페이스에 이미 파일이 있습니다. 템플릿 생성을 위해 빈 폴더를 준비하거나, "
                "생성할 위치를 명시적으로 지정해주세요."
            )

        template, confidence = _classify_request(request)
        if confidence < 0.7:
            return (
                "요청이 모호합니다. 어떤 프로젝트를 원하시나요?\n"
                "- HTML/CSS 기반 정적 웹사이트\n"
                "- 단일 Python 스크립트\n"
                "- React 프론트엔드\n"
                "원하는 템플릿을 명확히 알려주세요."
            )

        if template == TemplateType.HTML:
            _create_html_template(root)
            summary = "HTML/CSS/JS 정적 웹사이트 기본 구조"
        elif template == TemplateType.PYTHON:
            _create_python_template(root)
            summary = "간단한 Python 스크립트 프로젝트"
        elif template == TemplateType.REACT:
            _create_react_template(root)
            summary = "React 기반 프론트엔드 프로젝트"
        else:
            return "인식한 템플릿이 없습니다. 다른 방식으로 요청해 주세요."

        return (
            f"✅ {summary}를 생성했습니다.\n"
            "필요에 따라 추가 패키지 설치나 환경 구성을 진행하세요."
        )

    return [generate_project_scaffold]


def _workspace_has_content(root: Path) -> bool:
    for entry in root.iterdir():
        if entry.name.startswith("."):
            continue
        return True
    return False


def _classify_request(request: str) -> Tuple[str, float]:
    lowered = request.lower()
    best_template = ""
    best_score = 0.0

    for template, keywords in TEMPLATE_KEYWORDS.items():
        score = 0.0
        mandatory_hits = sum(1 for token in keywords["mandatory"] if token in lowered)
        optional_hits = sum(1 for token in keywords["optional"] if token in lowered)

        if keywords["mandatory"] and mandatory_hits == 0:
            continue

        score = 0.7 if mandatory_hits > 0 else 0.0
        score += optional_hits * 0.1

        if score > best_score:
            best_score = score
            best_template = template

    confidence = min(best_score, 1.0)
    return best_template, confidence


def _create_html_template(root: Path) -> None:
    (root / "index.html").write_text(
        """<!DOCTYPE html>
<html lang=\"ko\">
  <head>
    <meta charset=\"UTF-8\" />
    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />
    <title>DocCo Starter</title>
    <link rel=\"stylesheet\" href=\"style.css\" />
  </head>
  <body>
    <main class=\"container\">
      <h1>DocCo HTML/CSS 템플릿</h1>
      <p>스타일과 스크립트를 자유롭게 수정해보세요!</p>
      <button id=\"actionBtn\">버튼 클릭</button>
    </main>
    <script src=\"main.js\"></script>
  </body>
</html>
""",
        encoding="utf-8",
    )

    (root / "style.css").write_text(
        """body {\n  font-family: 'Segoe UI', sans-serif;\n  margin: 0;\n  background: #f5f7fb;\n  color: #1f2a4a;\n}\n\n.container {\n  max-width: 720px;\n  margin: 120px auto;\n  text-align: center;\n}\n\nbutton {\n  margin-top: 24px;\n  padding: 12px 24px;\n  border-radius: 6px;\n  border: none;\n  background: #006adc;\n  color: #fff;\n  font-size: 16px;\n  cursor: pointer;\n}\n\nbutton:hover {\n  background: #0053aa;\n}\n""",
        encoding="utf-8",
    )

    (root / "main.js").write_text(
        """document.getElementById('actionBtn').addEventListener('click', () => {\n  alert('DocCo 템플릿에서 반갑습니다!');\n});\n""",
        encoding="utf-8",
    )


def _create_python_template(root: Path) -> None:
    (root / "main.py").write_text(
        dedent(
            '''
            """DocCo Python 템플릿."""

            from __future__ import annotations


            def solve() -> None:
                """비즈니스 로직을 작성하세요."""
                print("DocCo Python 템플릿을 실행했습니다!")


            if __name__ == "__main__":
                solve()
            '''
        ).lstrip(),
        encoding="utf-8",
    )

    (root / "requirements.txt").write_text("# 필요한 패키지를 여기에 추가하세요\n", encoding="utf-8")

    (root / "README.md").write_text(
        """# DocCo Python 템플릿\n\n## 실행 방법\n```bash\npython main.py\n```\n""",
        encoding="utf-8",
    )


def _create_react_template(root: Path) -> None:
    (root / "package.json").write_text(
        """{\n  \"name\": \"docco-react-starter\",\n  \"version\": \"0.1.0\",\n  \"private\": true,\n  \"scripts\": {\n    \"start\": \"npx serve public\",\n    \"dev\": \"npm run start\"\n  },\n  \"dependencies\": {\n    \"react\": \"^18.3.0\",\n    \"react-dom\": \"^18.3.0\"\n  }\n}\n""",
        encoding="utf-8",
    )

    src_dir = root / "src"
    public_dir = root / "public"
    src_dir.mkdir(parents=True, exist_ok=True)
    public_dir.mkdir(parents=True, exist_ok=True)

    (public_dir / "index.html").write_text(
        """<!DOCTYPE html>\n<html lang=\"ko\">\n  <head>\n    <meta charset=\"UTF-8\" />\n    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n    <title>DocCo React Starter</title>\n  </head>\n  <body>\n    <div id=\"root\"></div>\n    <script type=\"module\" src=\"../src/index.jsx\"></script>\n  </body>\n</html>\n""",
        encoding="utf-8",
    )

    (src_dir / "App.jsx").write_text(
        """export default function App() {\n  return (\n    <main style={{ padding: '48px', fontFamily: 'Segoe UI, sans-serif' }}>\n      <h1>DocCo React 템플릿</h1>\n      <p>컴포넌트를 추가하며 프로젝트를 확장해보세요.</p>\n    </main>\n  );\n}\n""",
        encoding="utf-8",
    )

    (src_dir / "index.jsx").write_text(
        """import React from 'react';\nimport { createRoot } from 'react-dom/client';\nimport App from './App.jsx';\n\nconst rootElement = document.getElementById('root');\ncreateRoot(rootElement).render(<App />);\n""",
        encoding="utf-8",
    )
