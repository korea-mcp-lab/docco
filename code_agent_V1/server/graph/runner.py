"""LangGraph 실행 래퍼."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
import json
import os
from pathlib import Path
import re
from textwrap import dedent
from typing import Any, Dict, Iterable, List, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from server.config import Settings
from server.graph.state import DoccoState
from server.graph.agent import DOC_CO_SYSTEM_PROMPT, build_docco_graph
from server.tools import build_workspace_tools
from server.tools.filesystem import get_file_changes, clear_file_changes, generate_diff

logger = logging.getLogger(__name__)


@dataclass
class PlanSession:
    workspace: Path
    stage: str = "awaiting_goal"
    goal: Optional[str] = None
    plan_markdown: Optional[str] = None
    plan_structure: Dict[str, List[str]] = field(default_factory=dict)
    plan_token: Optional[str] = None
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class GraphResult:
    """LangGraph 실행 결과 포맷."""

    output: str
    conversation_id: Optional[str] = None
    trace_id: Optional[str] = None
    task_results: Optional[List[Dict[str, str]]] = None
    progress_log: Optional[List[str]] = None
    plan_preview: Optional[Dict[str, Any]] = None
    file_changes: Optional[List[Dict[str, Any]]] = None


class GraphRunner:
    """Intent 라우팅과 Plan Mode를 담당하는 LangGraph 실행기."""

    def __init__(self) -> None:
        self._settings: Optional[Settings] = None
        self._workspace_root: Optional[Path] = None
        self._tools = []
        self._tool_map: Dict[str, Any] = {}
        self._router_graph = None
        self._model: Optional[ChatOpenAI] = None
        self._classifier: Optional[ChatOpenAI] = None
        self._executor_agent = None
        self._executor_memory = None
        self._plan_sessions: Dict[str, PlanSession] = {}

    def configure(self, settings: Settings, workspace_root: Optional[Path] = None) -> None:
        """설정 정보를 기반으로 라우터 그래프와 에이전트를 초기화한다."""

        root = workspace_root.resolve() if workspace_root else settings.resolved_workspace
        tools = build_workspace_tools(root)
        tool_map = {tool.name: tool for tool in tools}

        model = ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0.2,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        classifier = ChatOpenAI(
            model=os.getenv("OPENAI_CLASSIFIER_MODEL", "gpt-4o-mini"),
            temperature=0.0,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )

        executor_agent, executor_memory = build_docco_graph(settings, root)

        self._settings = settings
        self._workspace_root = root
        self._tools = tools
        self._tool_map = tool_map
        self._model = model
        self._classifier = classifier
        self._executor_agent = executor_agent
        self._executor_memory = executor_memory
        self._router_graph = self._build_router_graph()
        self._plan_sessions = {}

    async def ainvoke(self, payload: Dict[str, Any]) -> GraphResult:
        if self._settings is None:
            raise NotImplementedError("GraphRunner가 아직 초기화되지 않았습니다.")

        user_input: str = (payload.get("input") or "").strip()
        if not user_input:
            return GraphResult(output="⚠️ 빈 요청은 처리할 수 없습니다.")

        workspace = payload.get("workspace")
        conversation_id = payload.get("conversation_id") or uuid.uuid4().hex

        requested_root = Path(workspace).resolve() if workspace else self._settings.resolved_workspace
        if self._workspace_root is None or self._workspace_root != requested_root:
            self.configure(self._settings, requested_root)

        if user_input == "/plan":
            session = PlanSession(workspace=requested_root)
            self._plan_sessions[conversation_id] = session
            return GraphResult(
                output="Plan 모드를 시작합니다. 이루고 싶은 목표를 자연어로 설명해주세요.",
                conversation_id=conversation_id,
                progress_log=[
                    "🧭 Plan 모드를 시작합니다.",
                    "✍️ 목표를 입력해주세요.",
                ],
            )

        session = self._plan_sessions.get(conversation_id)
        if session:
            if user_input.startswith("/plan-run"):
                return self._handle_plan_run(conversation_id, session, user_input)
            if session.stage == "awaiting_goal":
                return self._handle_plan_goal(conversation_id, session, user_input)
            if session.stage == "awaiting_revision":
                lowered = user_input.lower()
                cancel_keywords = ["중지", "그만", "필요없", "괜찮", "완료", "고마워"]
                revise_keywords = ["수정", "변경", "update", "고쳐", "고치"]
                solve_keywords = ["네", "해결", "yes", "해결해", "해결해볼까요"]
                
                if any(keyword in lowered for keyword in cancel_keywords):
                    session.stage = "completed"
                    session.updated_at = datetime.utcnow()
                    self._plan_sessions[conversation_id] = session
                    return GraphResult(
                        output="실패한 Task를 유지한 채 Plan 흐름을 종료합니다. 필요하면 `/plan` 명령으로 새 Plan을 시작할 수 있습니다.",
                        conversation_id=conversation_id,
                        progress_log=["🛑 Plan 재작성 없이 종료했습니다."],
                    )
                if any(keyword in lowered for keyword in solve_keywords):
                    # 오류 해결을 위한 새로운 플랜 생성
                    original_goal = session.goal or ""
                    error_context = "이전 Plan 실행 중 발생한 오류를 해결하기 위해 Plan을 재구성합니다. 추상적인 Task를 제거하고 구체적이고 실행 가능한 Task만 포함합니다."
                    new_goal = f"{original_goal}\n\n[오류 해결]\n{error_context}"
                    return self._handle_plan_goal(conversation_id, session, new_goal)
                if any(keyword in lowered for keyword in revise_keywords):
                    return self._handle_plan_revision(conversation_id, session, user_input)
                if user_input.startswith("/"):
                    # 다른 명령은 일반 라우터로 전달
                    pass
                else:
                    return GraphResult(
                        output="Plan을 다시 정리하려면 'Plan 수정: ...' 형태로 지침을 알려주시거나 `/plan` 명령을 사용하세요.",
                        conversation_id=conversation_id,
                        progress_log=["ℹ️ Plan 수정 안내만 제공합니다."],
                    )

        if user_input.startswith("/plan-run"):
            return GraphResult(
                output="Plan을 먼저 생성한 뒤 실행할 수 있습니다. `/plan` 명령으로 새 Plan을 만들어주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ Plan 세션을 찾지 못했습니다."],
            )

        initial_state: DoccoState = {
            "user_request": user_input,
            "workspace": str(requested_root),
            "progress_log": [],
            "task_results": [],
            "metadata": {"conversation_id": conversation_id},
        }

        result_state: DoccoState = await self._router_graph.ainvoke(initial_state)

        return GraphResult(
            output=result_state.get("metadata", {}).get("response_text", ""),
            conversation_id=conversation_id,
            trace_id=result_state.get("metadata", {}).get("trace_id"),
            task_results=result_state.get("task_results"),
            progress_log=result_state.get("progress_log"),
        )

    # ------------------------------------------------------------------
    # 그래프 구성
    # ------------------------------------------------------------------

    def _build_router_graph(self):
        graph = StateGraph(DoccoState)

        graph.add_node("ingest", self._node_ingest)
        graph.add_node("classify_intent", self._node_classify_intent)
        graph.add_node("documents", self._node_generate_documents)
        graph.add_node("file_summary", self._node_file_summary)
        graph.add_node("execute_phase", self._node_execute_phase)
        graph.add_node("project_scaffold", self._node_project_scaffold)
        graph.add_node("analysis", self._node_analysis)
        graph.add_node("general", self._node_general_chat)

        graph.set_entry_point("ingest")
        graph.add_edge("ingest", "classify_intent")
        graph.add_conditional_edges("classify_intent", self._route_from_intent)
        graph.add_edge("documents", END)
        graph.add_edge("file_summary", END)
        graph.add_edge("execute_phase", END)
        graph.add_edge("project_scaffold", END)
        graph.add_edge("analysis", END)
        graph.add_edge("general", END)

        return graph.compile()

    # ------------------------------------------------------------------
    # 노드 구현
    # ------------------------------------------------------------------

    def _node_ingest(self, state: DoccoState) -> DoccoState:
        progress = state.setdefault("progress_log", [])
        progress.append("🟢 사용자 요청을 수신했습니다.")
        state.setdefault("task_results", [])
        state.setdefault("metadata", {})
        return state

    def _node_classify_intent(self, state: DoccoState) -> DoccoState:
        request = state.get("user_request", "")
        lowered = request.lower()

        stack_summary = self._call_tool("detect_workspace_stack")
        state["stack_summary"] = stack_summary
        progress = state.setdefault("progress_log", [])
        progress.append("🧠 워크스페이스 스택 정보를 수집했습니다.")

        intent = "general"
        intent_score = 0.0
        if any(keyword in lowered for keyword in ("spec", "plan", "계획", "설계")):
            intent = "generate_documents"
            intent_score = 1.0
        elif any(keyword in lowered for keyword in ("phase", "실행", "단계")):
            intent = "execute_phase"
            intent_score = 1.0
        elif any(keyword in lowered for keyword in ("scaffold", "템플릿", "starter", "프로젝트 만들어", "프로젝트 생성")):
            intent = "project_scaffold"
            intent_score = 1.0
        elif (
            any(keyword in lowered for keyword in ("트리", "tree", "구조"))
            and any(keyword in lowered for keyword in ("파일", "파일들", "structure", "summary"))
        ) or "file.md" in lowered:
            intent = "file_summary"
            intent_score = 1.0
        elif "react" in lowered or "리액트" in lowered:
            if "react" in stack_summary.lower():
                intent = "react_analysis"
                intent_score = 1.0
            else:
                progress.append("ℹ️ React 관련 요청이지만 현재 워크스페이스에서 React 단서를 찾지 못했습니다.")

        if intent == "general" and self._classifier is not None:
            classification_prompt = dedent(
                f"""
                다음 사용자의 요청과 워크스페이스 정보를 보고 아래 분류 중 하나를 선택하세요.
                - generate_documents (Spec/Plan 생성)
                - execute_phase (Plan.md의 Phase 실행)
                - project_scaffold (빈 워크스페이스 템플릿 생성)
                - react_analysis (React 혹은 프론트 구조 분석)
                - file_summary (워크스페이스 파일 트리/요약 작성)
                - general (그 외 일반 대화/지원)

                사용자 요청: {request}
                워크스페이스 스택 정보: {stack_summary}

                결과는 JSON 형식으로 출력하세요. 예: {{"label": "general", "confidence": 0.65}}
                confidence는 0과 1 사이의 값으로, 선택한 라벨에 대한 확신도를 의미합니다.
                """
            ).strip()
            response = self._classifier.invoke(
                [
                    SystemMessage(content="당신은 DocCo의 인텐트 분류기입니다."),
                    HumanMessage(content=classification_prompt),
                ]
            )
            candidate_raw = self._ensure_text(response).strip()
            label_map = {
                "generate_documents": "generate_documents",
                "execute_phase": "execute_phase",
                "project_scaffold": "project_scaffold",
                "react_analysis": "react_analysis",
                "file_summary": "file_summary",
                "general": "general",
            }
            try:
                data = json.loads(candidate_raw)
                candidate_label = str(data.get("label", "")).lower()
                candidate_score = float(data.get("confidence", 0.0) or 0.0)
            except (json.JSONDecodeError, TypeError, ValueError):
                candidate_label = candidate_raw.lower()
                candidate_score = 0.0
            label_map = {
                key: value for key, value in label_map.items() if key in candidate_label
            }
            selected = next(iter(label_map.values()), None)
            if selected:
                intent = selected
                intent_score = max(intent_score, candidate_score)

        state["intent_score"] = intent_score
        state["intent"] = intent
        progress.append(f"🚦 인텐트가 '{intent}'로 분류되었습니다.")
        return state

    def _route_from_intent(self, state: DoccoState) -> str:
        intent = state.get("intent", "general")
        return {
            "generate_documents": "documents",
            "file_summary": "file_summary",
            "execute_phase": "execute_phase",
            "project_scaffold": "project_scaffold",
            "react_analysis": "analysis",
        }.get(intent, "general")

    def _node_generate_documents(self, state: DoccoState) -> DoccoState:
        if self._model is None:
            raise RuntimeError("LLM 모델이 초기화되지 않았습니다.")

        progress = state.setdefault("progress_log", [])
        progress.append("🧭 문서 생성 시퀀스를 시작합니다.")

        request_text = state.get("user_request", "")
        confidence = float(state.get("intent_score") or 0.0)
        if not request_text.strip().startswith("/plan"):
            suggestion = (
                "플랜모드로 작업을 수정하고 싶으신가요? `/plan`을 이용해보세요!"
                if confidence >= 0.7
                else "Plan 문서를 생성하려면 `/plan` 명령으로 Plan 모드를 시작해주세요."
            )
            progress.append("ℹ️ `/plan` 명령 없이 문서를 생성하지 않습니다.")
            state.setdefault("metadata", {})["response_text"] = suggestion
            state["task_results"] = []
            return state

        overview = self._call_tool("scan_workspace_overview", max_depth=3, max_entries=160)
        stack = state.get("stack_summary") or self._call_tool("detect_workspace_stack")
        progress.append("📂 워크스페이스 개요와 스택 정보를 확보했습니다.")

        request = state.get("user_request", "")
        spec_prompt = dedent(
            f"""
            사용자 요청: {request}

            워크스페이스 개요:
            {overview}

            기술 스택 추정:
            {stack}

            위 정보를 바탕으로 Spec.md를 작성하세요.
            - 확인된 사실만을 사용하고, 불확실한 내용은 "확인 필요"로 명시하세요.
            - Markdown으로 작성하며 `# Spec`으로 시작하세요.
            - 각 섹션은 4~6줄 이내로 간결하게 유지합니다.
            """
        ).strip()

        spec_response = self._model.invoke(
            [
                SystemMessage(content="당신은 DocCo의 프로젝트 분석가입니다."),
                HumanMessage(content=spec_prompt),
            ]
        )
        spec_content = self._ensure_text(spec_response)
        progress.append("📝 Spec.md 초안을 작성했습니다.")

        safe_spec = spec_content.replace("{", "{{").replace("}", "}}")
        phase_limit = max(2, min(5, len([line for line in spec_content.splitlines() if line.strip()]) // 12 + 2))
        plan_prompt = dedent(
            f"""
            아래는 최신 Spec.md 내용입니다:
            {safe_spec}

            위 Spec을 달성하기 위한 실행 계획 Plan.md를 작성하세요.
            - Phase는 최소 2개, 최대 {phase_limit}개로 제한합니다.
            - 각 Phase는 3~5개의 체크박스 Task로 구성합니다.
            - 실제로 확인한 파일/작업만 포함하고, 불확실한 Task는 "확인 필요"로 표시합니다.
            - Markdown으로 작성하며 `## Phase n` 형식을 사용하세요.
            """
        ).strip()

        plan_response = self._model.invoke(
            [
                SystemMessage(content="당신은 DocCo의 프로젝트 설계자입니다."),
                HumanMessage(content=plan_prompt),
            ]
        )
        plan_content = self._ensure_text(plan_response)
        progress.append("🗂 Plan.md 초안을 작성했습니다.")

        self._call_tool("write_project_document", filename="Spec.md", contents=spec_content)
        self._call_tool("write_project_document", filename="Plan.md", contents=plan_content)
        progress.append("💾 Spec.md와 Plan.md를 저장했습니다.")

        plan_structure = self._parse_plan_structure(plan_content)
        state["plan_structure"] = plan_structure
        state["plan_markdown"] = plan_content

        phase_summary_lines = [
            f"- {phase} ({len(tasks)}개 작업)" for phase, tasks in plan_structure.items()
        ] or ["- Phase 1 (작업 미정)"]

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        task_results = [
            {"task": "Spec.md 작성", "status": "success", "details": "Spec.md 자동 생성"},
            {"task": "Plan.md 작성", "status": "success", "details": "Plan.md 자동 생성"},
        ]
        state["task_results"] = task_results
        self._append_progress_entry(
            phase="Plan Setup",
            task_results=task_results,
            note=f"요청: {request}\n생성 시각: {timestamp}",
        )

        response_text = (
            "Spec.md와 Plan.md를 생성했습니다. docs 폴더에서 확인할 수 있습니다. "
            "각 Phase는 Plan.md에서 바로 확인할 수 있으며, /execute Phase n 명령으로 실행하세요.\n\n"
            "### Phase 개요\n" + "\n".join(phase_summary_lines)
        )
        state.setdefault("metadata", {})["response_text"] = response_text
        progress.append("✅ 문서 생성 플로우가 완료되었습니다.")
        return state

    def _node_file_summary(self, state: DoccoState) -> DoccoState:
        progress = state.setdefault("progress_log", [])
        progress.append("🌲 워크스페이스 트리 요약을 준비합니다.")

        overview = self._call_tool("scan_workspace_overview", max_depth=6, max_entries=400)
        file_listing = self._call_tool("list_workspace_files")
        if file_listing.startswith("⚠️"):
            progress.append("⚠️ 파일 목록을 가져오지 못했습니다.")
            state.setdefault("metadata", {})["response_text"] = file_listing
            state["task_results"] = []
            return state

        file_paths = [line.strip() for line in file_listing.splitlines() if line.strip()]

        def _describe(path: str, head: str) -> str:
            ext = Path(path).suffix.lower()
            ext_desc = {
                ".js": "주요 로직을 포함한 JavaScript 파일",
                ".ts": "TypeScript 소스 파일",
                ".tsx": "React 컴포넌트를 포함한 TypeScript(JSX) 파일",
                ".jsx": "React 컴포넌트를 포함한 JavaScript(JSX) 파일",
                ".css": "스타일 정의가 담긴 CSS 파일",
                ".md": "프로젝트 설명을 담은 Markdown 문서",
                ".json": "환경 또는 의존성을 정의한 JSON 설정 파일",
                ".env": "환경 변수를 정의한 설정 파일",
                ".py": "Python 스크립트 또는 모듈 파일",
                ".html": "정적 페이지 구조를 담은 HTML 파일",
            }
            base_desc = ext_desc.get(ext, "프로젝트에서 사용하는 파일")
            first_sentence = f"`{path}` 파일은 {base_desc}입니다."
            head_line = head.strip().replace("`", "'")
            if head_line:
                preview = head_line[:120]
                second_sentence = f"주요 시작 내용: {preview}"
            else:
                second_sentence = "주요 내용은 파일을 열어 확인해주세요."
            return f"- `{path}`: {first_sentence} {second_sentence}"

        summaries: List[str] = []
        for relative_path in file_paths:
            contents = self._call_tool("read_workspace_file", relative_path=relative_path)
            if contents.startswith("⚠️"):
                summaries.append(
                    f"- `{relative_path}`: 파일을 읽는 중 문제가 발생했습니다. 세부 정보: {contents}"
                )
                continue
            lines = contents.splitlines()
            head_line = next((line for line in lines if line.strip()), "")
            summaries.append(_describe(relative_path, head_line))

        overview_block = overview.strip() or "(파일이 없습니다)"
        summary_section = "\n".join(summaries) if summaries else "- (설명할 파일이 없습니다)"

        file_md_lines = [
            "# Workspace Files",
            "",
            "## 트리 구조",
            "```",
            overview_block,
            "```",
            "",
            "## 파일 설명",
            summary_section,
            "",
        ]
        file_md_content = "\n".join(file_md_lines)
        write_result = self._call_tool(
            "write_workspace_file", relative_path="docs/file.md", contents=file_md_content
        )
        if write_result.startswith("⚠️"):
            progress.append("⚠️ file.md 저장 중 문제가 발생했습니다.")
        else:
            progress.append("📝 file.md에 파일 요약을 기록했습니다.")

        response_lines = [
            "워크스페이스 트리와 파일 요약을 `docs/file.md`에 정리했습니다.",
            "아래는 현재 트리 구조입니다:",
            "```",
            overview_block,
            "```",
        ]
        if write_result.startswith("⚠️"):
            response_lines.append(write_result)
        else:
            response_lines.append("file.md 작성 결과: " + write_result)

        state.setdefault("metadata", {})["response_text"] = "\n".join(response_lines)
        task_status = "failed" if write_result.startswith("⚠️") else "success"
        state["task_results"] = [
            {"task": "파일 트리 요약 작성", "status": task_status, "details": write_result}
        ]
        progress.append(
            "✅ 파일 요약 작성을 완료했습니다."
            if task_status == "success"
            else "⚠️ 파일 요약 작성 결과를 확인해주세요."
        )
        return state

    def _node_execute_phase(self, state: DoccoState) -> DoccoState:
        request = state.get("user_request", "")
        progress = state.setdefault("progress_log", [])
        progress.append("🧪 Plan 실행 시퀀스를 준비합니다.")

        phase_key = self._extract_phase_identifier(request)
        phases = self._read_plan_phases()
        if not phases:
            state.setdefault("metadata", {})["response_text"] = (
                "Plan.md를 찾을 수 없거나 Phase 정보가 없습니다. 먼저 문서를 생성해주세요."
            )
            progress.append("⚠️ Plan.md Phase 정보를 찾지 못했습니다.")
            return state

        if phase_key not in phases:
            available = ", ".join(phases.keys()) or "없음"
            state.setdefault("metadata", {})["response_text"] = (
                f"요청한 {phase_key}를 찾을 수 없습니다. 사용 가능한 Phase: {available}"
            )
            progress.append(f"⚠️ {phase_key}가 Plan.md에 없습니다.")
            return state

        tasks = phases[phase_key]
        total_tasks = len(tasks)
        phase_outline = "\n".join(f"  - {item}" for item in tasks) or "  - (Task 없음)"
        progress.append(f"📑 {phase_key}에 포함된 {total_tasks}개의 Task를 실행합니다.")

        conversation_id = state.get("metadata", {}).get("conversation_id", uuid.uuid4().hex)
        task_results: List[Dict[str, str]] = []
        trace_id: Optional[str] = None

        for index, task in enumerate(tasks, start=1):
            thread_id = f"{conversation_id}:{phase_key}:{index}"
            progress.append(f"🚀 {phase_key} — Task {index}/{total_tasks}: {task}")
            messages = [
                SystemMessage(content=DOC_CO_SYSTEM_PROMPT),
                HumanMessage(
                    content=dedent(
                        f"""
                        다음 Task를 수행합니다. 아래 안전 수칙을 반드시 준수하세요.

                        - Task: {task}
                        - 현재 Phase: {phase_key}
                        - Plan.md에 명시된 작업 범위와 파일만 수정합니다. 존재하지 않는 파일은 만들지 않습니다.
                        - Phase 전체 체크리스트:
{phase_outline}
                        - 파일을 수정하기 전에 `read_workspace_file`로 최신 내용을 확인하고 필요한 부분만 최소한으로 변경합니다.
                        - **코드 변경이 필요한 Task인 경우 반드시 `write_workspace_file` tool을 사용하여 실제로 파일을 수정해야 합니다.**
                        - 코드를 읽기만 하고 수정하지 않으면 작업이 완료된 것으로 간주되지 않습니다.
                        - 새 파일 생성이나 대규모 리팩터링은 Task에 명시된 경우에만 수행합니다.
                        - 변경 사항을 요약할 때 수정한 파일 경로와 핵심 변경 요점을 bullet 형식으로 정리합니다.
                        - 작업이 이미 완료되어 변경이 불필요하면 그 사실과 근거를 보고합니다.
                        
                        **중요: 문서화 작업 처리**
                        - Task에 "문서화", "기록", "정리", "문서 작성" 등의 키워드가 포함된 경우:
                          * `write_project_document` tool을 사용하여 Progress.md 파일에 작성합니다.
                          * filename으로는 반드시 `Progress.md`만 전달하세요 (경로 없이 파일명만).
                          * `docs/Progress.md`처럼 경로를 포함하지 마세요. tool이 자동으로 docs 폴더에 저장합니다.
                          * 다른 파일(예: README.md, 별도 문서)에 작성하지 마세요.
                          * Progress.md에 작성할 내용: Task에서 요청한 문서화 내용을 명확하게 기록합니다.
                        - 문서화 작업은 코드 변경 없이 Progress.md에만 기록하면 됩니다.
                        """
                    ).strip()
                ),
            ]

            error_reason = None
            try:
                output, trace = self._invoke_executor(messages, thread_id, intent="execute_phase")
                detail = self._safe_strip(output)
                lowered = detail.lower()
                if not detail:
                    status = "info"
                elif any(keyword in lowered for keyword in ["실패", "오류", "error", "불가", "문제", "중단"]):
                    status = "failed"
                    error_reason = detail  # 실패 이유 저장
                else:
                    status = "success"
            except Exception as exc:  # pylint: disable=broad-except
                detail = f"오류로 중단되었습니다: {exc}"
                status = "failed"
                error_reason = str(exc)  # 예외 메시지를 실패 이유로 저장
                trace = None
                progress.append(f"❌ {phase_key} — Task {index} 수행 중 오류: {exc}")
            
            task_label = f"{phase_key} — {task}"
            task_results.append(
                {
                    "task": task_label,
                    "task_plain": self._safe_strip(task),
                    "status": status,
                    "details": detail,
                    "error_reason": self._safe_strip(error_reason) if error_reason is not None else "",  # 실패 이유 추가 (None이면 빈 문자열)
                }
            )
            trace_id = trace or trace_id
            icon = "✅" if status == "success" else "⚠️" if status == "info" else "❌"
            progress.append(f"{icon} {task_label} — {detail or '결과 요약 없음'}")

        self._append_progress_entry(phase_key, task_results)
        self._update_plan_checkboxes(phase_key, task_results)
        progress.append("☑️ Plan.md 체크박스를 갱신했습니다.")

        summary_lines = [f"{phase_key} 실행 결과:"]
        for entry in task_results:
            symbol = "✅" if entry.get("status") == "success" else "ℹ️"
            summary_lines.append(f"- {symbol} {entry.get('task', '')}")
        summary_lines.append("자세한 내용은 docs/Progress.md를 확인하세요.")

        state["task_results"] = task_results
        state.setdefault("metadata", {})["response_text"] = "\n".join(summary_lines)
        state["metadata"]["trace_id"] = trace_id
        return state

    def _node_project_scaffold(self, state: DoccoState) -> DoccoState:
        request = state.get("user_request", "")
        progress = state.setdefault("progress_log", [])
        progress.append("🧱 프로젝트 스캐폴드 생성을 실행합니다.")

        conversation_id = state.get("metadata", {}).get("conversation_id", uuid.uuid4().hex)
        # conversation_id를 그대로 thread_id로 사용하여 대화 히스토리 유지
        thread_id = conversation_id
        messages = [
            SystemMessage(content=DOC_CO_SYSTEM_PROMPT),
            HumanMessage(
                content=dedent(
                    f"""
                    사용자의 요청을 바탕으로 워크스페이스 템플릿을 생성하세요.
                    반드시 `generate_project_scaffold` 도구를 호출하고, 결과를 요약하세요.

                    사용자 요청: {request}
                    """
                ).strip()
            ),
        ]

        output, trace_id = self._invoke_executor(messages, thread_id, intent="project_scaffold")
        detail = self._safe_strip(output) or "프로젝트 템플릿 생성을 완료했습니다."
        progress.append("✅ 프로젝트 템플릿 생성 완료")

        state["task_results"] = [
            {
                "task": "프로젝트 템플릿 생성",
                "status": "success",
                "details": detail,
            }
        ]
        state.setdefault("metadata", {})["response_text"] = detail
        state["metadata"]["trace_id"] = trace_id
        return state

    def _node_analysis(self, state: DoccoState) -> DoccoState:
        request = state.get("user_request", "")
        progress = state.setdefault("progress_log", [])
        progress.append("🔍 프로젝트 구조 분석을 시작합니다.")

        conversation_id = state.get("metadata", {}).get("conversation_id", uuid.uuid4().hex)
        # conversation_id를 그대로 thread_id로 사용하여 대화 히스토리 유지
        thread_id = conversation_id
        messages = [
            SystemMessage(content=DOC_CO_SYSTEM_PROMPT),
            HumanMessage(
                content=dedent(
                    f"""
                    워크스페이스 구조를 분석하고 핵심 기술을 요약하세요.
                    - React 여부 등 주요 프레임워크는 워크스페이스 파일을 직접 확인하고 판단합니다.
                    - `scan_workspace_overview`, `list_workspace_files`, `read_workspace_file` 등을 활용해 구조를 설명하세요.

                    사용자 요청: {request}
                    """
                ).strip()
            ),
        ]

        output, trace_id = self._invoke_executor(messages, thread_id, intent="react_analysis")
        detail = self._safe_strip(output) or "워크스페이스 구조 분석을 완료했습니다."
        progress.append("✅ 구조 분석을 마쳤습니다.")

        state["task_results"] = [
            {
                "task": "워크스페이스 구조 분석",
                "status": "success",
                "details": detail,
            }
        ]
        state.setdefault("metadata", {})["response_text"] = detail
        state["metadata"]["trace_id"] = trace_id
        return state

    def _node_general_chat(self, state: DoccoState) -> DoccoState:
        request = state.get("user_request", "")
        progress = state.setdefault("progress_log", [])
        progress.append("💬 일반 대화를 처리합니다.")

        conversation_id = state.get("metadata", {}).get("conversation_id", uuid.uuid4().hex)
        # conversation_id를 그대로 thread_id로 사용하여 대화 히스토리 유지
        thread_id = conversation_id
        messages = [
            SystemMessage(content=DOC_CO_SYSTEM_PROMPT),
            HumanMessage(content=request),
        ]

        output, trace_id = self._invoke_executor(messages, thread_id, intent="general")
        detail = self._safe_strip(output) or "요청을 처리했습니다. 추가 질문이 있으면 말씀해주세요."
        state.setdefault("metadata", {})["response_text"] = detail
        state["metadata"]["trace_id"] = trace_id
        state["task_results"] = []
        progress.append("✅ 일반 대화가 완료되었습니다.")
        return state

    # ------------------------------------------------------------------
    # 헬퍼 메서드
    # ------------------------------------------------------------------

    def _safe_strip(self, text: Optional[str]) -> str:
        """안전하게 문자열을 strip합니다. None이나 빈 값도 처리합니다.
        
        Args:
            text: strip할 문자열 (None 가능)
            
        Returns:
            strip된 문자열 (None이면 빈 문자열 반환)
        """
        if text is None:
            return ""
        return str(text).strip()

    def _handle_plan_goal(
        self, conversation_id: str, session: PlanSession, goal_text: str
    ) -> GraphResult:
        goal = goal_text.strip()
        if not goal:
            return GraphResult(
                output="목표가 비어 있습니다. 어떤 작업을 수행할지 자세히 설명해주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ 목표 내용을 입력해주세요."],
            )

        progress: List[str] = ["🧭 Plan 목표를 접수했습니다."]
        try:
            plan_markdown, plan_structure, generation_progress, complexity = self._create_plan_documents(goal)
            progress.extend(generation_progress)
        except Exception as exc:  # pylint: disable=broad-except
            self._plan_sessions.pop(conversation_id, None)
            progress.append(f"❌ Plan 생성 중 오류: {exc}")
            return GraphResult(
                output="Plan 생성 중 오류가 발생했습니다. `/plan` 명령으로 다시 시도해주세요.",
                conversation_id=conversation_id,
                progress_log=progress,
            )

        # 복잡한 경우 사용자에게 확인 요청
        if complexity == "complex":
            plan_token = uuid.uuid4().hex
            session.goal = goal
            session.plan_markdown = plan_markdown
            session.plan_structure = plan_structure
            session.plan_token = plan_token
            session.stage = "ready"
            session.updated_at = datetime.utcnow()
            self._plan_sessions[conversation_id] = session

            preview_tasks = [
                {"phase": phase, "items": items}
                for phase, items in plan_structure.items()
            ]

            plan_preview = {
                "goal": goal,
                "plan_markdown": plan_markdown,
                "plan_token": plan_token,
                "tasks": preview_tasks,
                "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
            }

            progress.append("⚠️ 복잡한 작업이므로 Plan을 확인해주세요.")
            
            return GraphResult(
                output=(
                    "Plan.md를 생성했습니다. 이 작업은 복잡도가 높아 여러 단계로 나누어 진행됩니다.\n\n"
                    "내용을 확인한 뒤 실행 버튼을 눌러주세요. "
                    "Plan을 수정하려면 'Plan 수정: ...' 형태로 지침을 알려주세요."
                ),
                conversation_id=conversation_id,
                progress_log=progress,
                plan_preview=plan_preview,
            )

        plan_token = uuid.uuid4().hex
        session.goal = goal
        session.plan_markdown = plan_markdown
        session.plan_structure = plan_structure
        session.plan_token = plan_token
        session.stage = "ready"
        session.updated_at = datetime.utcnow()
        self._plan_sessions[conversation_id] = session

        preview_tasks = [
            {"phase": phase, "items": items}
            for phase, items in plan_structure.items()
        ]

        plan_preview = {
            "goal": goal,
            "plan_markdown": plan_markdown,
            "plan_token": plan_token,
            "tasks": preview_tasks,
            "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
        }

        progress.append("✅ Plan 미리보기가 준비되었습니다.")

        return GraphResult(
            output="Plan.md를 생성했습니다. 내용을 확인한 뒤 실행 버튼을 눌러주세요.",
            conversation_id=conversation_id,
            progress_log=progress,
            plan_preview=plan_preview,
        )

    def _handle_plan_revision(
        self, conversation_id: str, session: PlanSession, revision_text: str
    ) -> GraphResult:
        revision = revision_text.strip()
        if not revision:
            return GraphResult(
                output="Plan을 어떻게 수정할지 자연어로 알려주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ Plan 수정 지침을 입력해주세요."],
            )

        progress: List[str] = ["🛠️ Plan 수정 요청을 접수했습니다."]
        combined_goal = f"{(session.goal or '').strip()}\n\n[Plan 수정 지침]\n{revision}".strip()
        try:
            plan_markdown, plan_structure, generation_progress, complexity = self._create_plan_documents(combined_goal)
            progress.extend(generation_progress)
        except Exception as exc:  # pylint: disable=broad-except
            progress.append(f"❌ Plan 수정 중 오류: {exc}")
            return GraphResult(
                output="Plan 수정 중 오류가 발생했습니다. 다른 지침으로 다시 시도해주세요.",
                conversation_id=conversation_id,
                progress_log=progress,
            )

        plan_token = uuid.uuid4().hex
        session.goal = combined_goal
        session.plan_markdown = plan_markdown
        session.plan_structure = plan_structure
        session.plan_token = plan_token
        session.stage = "ready"
        session.updated_at = datetime.utcnow()
        self._plan_sessions[conversation_id] = session

        preview_tasks = [
            {"phase": phase, "items": items}
            for phase, items in plan_structure.items()
        ]

        plan_preview = {
            "goal": combined_goal,
            "plan_markdown": plan_markdown,
            "plan_token": plan_token,
            "tasks": preview_tasks,
            "generated_at": datetime.utcnow().isoformat(timespec="seconds"),
        }

        progress.append("✅ 수정된 Plan 미리보기를 준비했습니다.")

        return GraphResult(
            output="Plan.md를 수정했습니다. 내용을 확인한 뒤 실행 버튼을 눌러주세요.",
            conversation_id=conversation_id,
            progress_log=progress,
            plan_preview=plan_preview,
        )

    def _handle_plan_run(
        self, conversation_id: str, session: PlanSession, user_input: str
    ) -> GraphResult:
        parts = user_input.split(maxsplit=1)
        token = parts[1].strip() if len(parts) > 1 else ""
        if not token or not session.plan_token or token != session.plan_token:
            return GraphResult(
                output="Plan 실행 토큰이 일치하지 않습니다. Plan 내용을 다시 확인해주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ 잘못된 Plan 실행 요청입니다."],
            )

        plan_path = (self._workspace_root or Path.cwd()) / "docs" / "Plan.md"
        plan_markdown = ""
        if plan_path.exists():
            plan_markdown = plan_path.read_text(encoding="utf-8")
        elif session.plan_markdown:
            plan_markdown = session.plan_markdown

        if not plan_markdown.strip():
            return GraphResult(
                output="Plan.md가 비어 있어 실행할 수 없습니다. Plan을 먼저 작성하거나 다시 생성해주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ 실행 가능한 Plan 내용을 찾지 못했습니다."],
            )

        plan_structure = self._parse_plan_structure(plan_markdown)
        if not plan_structure:
            return GraphResult(
                output="Plan.md에서 실행할 Phase를 찾지 못했습니다. Plan 구성을 확인해주세요.",
                conversation_id=conversation_id,
                progress_log=["⚠️ Phase 정의가 없어 실행을 중단합니다."],
            )

        session.plan_markdown = plan_markdown
        session.plan_structure = plan_structure
        session.stage = "running"
        session.updated_at = datetime.utcnow()
        self._plan_sessions[conversation_id] = session

        try:
            return self._run_plan_execution(conversation_id, session, plan_structure)
        except Exception as exc:  # pylint: disable=broad-except
            return GraphResult(
                output="Plan 실행 중 예기치 않은 오류가 발생했습니다. 오류 로그를 확인해주세요.",
                conversation_id=conversation_id,
                progress_log=[
                    "❌ Plan 실행이 비정상적으로 종료되었습니다.",
                    f"에러 요약: {exc}",
                ],
            )

    def _create_plan_documents(
        self, goal: str
    ) -> tuple[str, Dict[str, List[str]], List[str], str]:
        if not self._model:
            raise RuntimeError("Planner 모델이 초기화되지 않았습니다.")

        progress: List[str] = []
        overview = self._call_tool("scan_workspace_overview", max_depth=3, max_entries=160)
        if overview.strip():
            progress.append("📂 워크스페이스 개요를 수집했습니다.")
        stack = self._call_tool("detect_workspace_stack")
        if stack.strip():
            progress.append("🧰 기술 스택 단서를 파악했습니다.")

        spec_prompt = dedent(
            f"""
            사용자 목표: "{goal}"

            워크스페이스 개요:
            {overview}

            기술 스택 추정:
            {stack}

            위 정보를 바탕으로 현재 상황과 목표를 명확히 정리한 Spec.md를 작성하세요.
            - 확인된 사실만 사용하고, 불확실한 내용은 "확인 필요"로 표기합니다.
            - Markdown으로 작성하며 `# Spec`으로 시작합니다.
            - 섹션 예: 개요, 목표, 현재 상태, 변경 대상, 주의사항.
            - 워크스페이스에서 존재 여부를 확인하지 못한 파일·폴더는 언급하더라도 "확인 필요"로 남깁니다.
            """
        ).strip()

        spec_response = self._model.invoke(
            [
                SystemMessage(content="당신은 DocCo 프로젝트의 사양 문서를 작성하는 어시스턴트입니다."),
                HumanMessage(content=spec_prompt),
            ]
        )
        spec_content = self._ensure_text(spec_response)
        progress.append("📝 Spec 초안을 작성했습니다.")

        # 복잡도 평가
        complexity, complexity_progress = self._assess_plan_complexity(goal, spec_content, overview)
        progress.extend(complexity_progress)

        # 복잡도에 따른 Plan 구조 결정
        if complexity == "simple":
            phase_range = "1~2개"
            task_range = "각 1~2개"
            phase_instruction = "Phase는 1~2개로 최소화합니다."
            task_instruction = "각 Phase는 1~2개의 Task로 최소화합니다. 단위 테스트 작성은 제외합니다."
        elif complexity == "medium":
            phase_range = "2~3개"
            task_range = "각 2~3개"
            phase_instruction = "Phase는 2~3개로 구성합니다."
            task_instruction = "각 Phase는 2~3개의 Task로 구성합니다. 단위 테스트 작성은 제외합니다."
        else:  # complex
            phase_range = "3~5개"
            task_range = "각 3~5개"
            phase_instruction = "Phase는 3~5개로 구성합니다. 복잡한 작업이므로 단계별로 신중하게 진행합니다."
            task_instruction = "각 Phase는 3~5개의 Task로 구성합니다. 단위 테스트 작성은 제외합니다."

        safe_spec = spec_content.replace("{", "{{").replace("}", "}}")
        plan_prompt = dedent(
            f"""
            아래는 최신 Spec 내용입니다:
            {safe_spec}

            위 Spec과 사용자 목표를 달성하기 위한 실행 계획 Plan.md를 작성하세요.
            
            복잡도: {complexity}
            - {phase_instruction}
            - {task_instruction}
            - 실제로 확인한 작업만 포함하고, 불확실한 Task는 "확인 필요"로 표시합니다.
            - Markdown으로 작성하며 `## Phase n` 형식을 사용하세요.
            - Task는 워크스페이스에 존재하는 파일/폴더 또는 Spec에 명시된 새 리소스만 다룹니다.
            - 새 파일이나 디렉터리 생성이 필요한 경우, Spec에서 확인된 경우에만 Task로 포함하고 생성 위치를 명확히 기재합니다.
            - 단위 테스트 작성, 복잡한 테스트 케이스는 기본적으로 제외합니다.
            - 코드 리팩토링이나 변경은 직관적으로 수행하며, 복잡한 경우 사용자에게 확인을 요청합니다.
            
            **중요: 추상적 Task 제거 규칙**
            - Task는 구체적이고 실행 가능해야 합니다. 추상적이거나 모호한 Task는 포함하지 마세요.
            - 다음 같은 추상적 Task는 포함하지 마세요:
              * "전략을 수립합니다", "전략을 설계합니다", "전략을 계획합니다"
              * "점검합니다", "검토합니다", "확인합니다" (단, 특정 파일/기능에 대한 구체적 확인은 가능)
              * "영향을 분석합니다", "영향을 평가합니다" (너무 많은 파일을 읽어야 함)
              * "최종 검토를 수행합니다", "종합적으로 확인합니다", "전체적으로 점검합니다"
              * "검증합니다", "테스트합니다" (단위 테스트 제외 규칙과 중복)
            - 대신 구체적인 작업으로 작성하세요:
              * "src/api/login/loginApi.ts 파일에서 중복된 함수를 제거합니다"
              * "공통 로직을 extractCommonLogic() 함수로 추출합니다"
              * "변경된 파일의 import 문을 업데이트합니다"
            - 각 Task는 하나의 구체적인 파일 수정이나 작업에 집중하세요.
            - 여러 파일을 읽어야 하는 추상적 작업은 Task로 포함하지 마세요.
            """
        ).strip()

        plan_response = self._model.invoke(
            [
                SystemMessage(content="당신은 DocCo 프로젝트 실행 계획을 작성하는 어시스턴트입니다."),
                HumanMessage(content=plan_prompt),
            ]
        )
        plan_content = self._ensure_text(plan_response)
        progress.append("🗂 Plan 초안을 작성했습니다.")

        self._call_tool("write_project_document", filename="Spec.md", contents=spec_content)
        self._call_tool("write_project_document", filename="Plan.md", contents=plan_content)
        progress.append("💾 Spec.md와 Plan.md를 저장했습니다.")

        plan_structure = self._parse_plan_structure(plan_content)
        return plan_content, plan_structure, progress, complexity

    def _assess_plan_complexity(
        self, goal: str, spec_content: str, overview: str
    ) -> tuple[str, List[str]]:
        """Plan의 복잡도를 평가합니다. LLM이 tool을 사용하여 관련 파일을 분석합니다."""
        if not self._model or not self._executor_agent:
            # 기본값: 중간 복잡도
            return "medium", []

        progress: List[str] = []
        progress.append("🔍 Plan 복잡도를 평가합니다.")

        # LLM이 tool을 사용하여 복잡도를 평가하도록 요청
        complexity_prompt = dedent(
            f"""
            사용자 목표: "{goal}"

            Spec 내용:
            {spec_content[:2000]}  # 너무 길면 잘라냄

            워크스페이스 개요:
            {overview[:1000]}

            위 정보를 바탕으로 작업의 복잡도를 평가하세요. 필요하면 `read_workspace_file`, `scan_workspace_overview`, `list_workspace_files` 등의 tool을 사용하여 관련 파일을 확인하세요.

            복잡도 평가 기준:
            - **simple**: 단일 파일 수정, 간단한 리팩토링, 작은 변경사항 (예: 변수명 변경, 간단한 함수 추가)
            - **medium**: 여러 파일 수정, 중간 규모 리팩토링, 여러 컴포넌트에 영향 (예: API 수정, 여러 파일 리팩토링)
            - **complex**: 대규모 변경, 아키텍처 변경, 많은 파일 수정, 사용자 확인 필요 (예: 전체 구조 변경, 새로운 기능 추가)

            평가 시 고려사항:
            - 수정해야 할 파일 수
            - 변경 범위의 크기
            - 다른 컴포넌트에 미치는 영향
            - 테스트 작성 필요 여부

            복잡도 평가 결과를 JSON 형식으로 반환하세요:
            {{"complexity": "simple|medium|complex", "reason": "복잡도 평가 이유"}}
            """
        ).strip()

        # Executor agent를 사용하여 LLM이 tool을 호출할 수 있도록 함
        conversation_id = uuid.uuid4().hex
        thread_id = f"{conversation_id}:complexity"
        messages = [
            SystemMessage(content="당신은 DocCo의 Plan 복잡도 평가 전문가입니다. tool을 사용하여 정확한 복잡도를 평가하세요."),
            HumanMessage(content=complexity_prompt),
        ]

        try:
            output, _ = self._invoke_executor(messages, thread_id, intent="complexity_assessment")
            
            # JSON 파싱 시도
            complexity = "medium"  # 기본값
            reason = ""
            
            try:
                import json
                # JSON 추출 시도
                json_match = re.search(r'\{[^}]+\}', output, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    complexity = data.get("complexity", "medium")
                    reason = data.get("reason", "")
            except (json.JSONDecodeError, AttributeError):
                # JSON 파싱 실패 시 텍스트에서 추출
                output_lower = output.lower()
                if "simple" in output_lower:
                    complexity = "simple"
                elif "complex" in output_lower:
                    complexity = "complex"
                else:
                    complexity = "medium"
                reason = output[:200]  # 처음 200자만 사용

            progress.append(f"📊 복잡도 평가 완료: {complexity}")
            if reason:
                progress.append(f"   이유: {reason[:100]}")

            return complexity, progress
        except Exception as exc:
            logger.warning(f"복잡도 평가 중 오류 발생: {exc}, 기본값(medium) 사용")
            progress.append("⚠️ 복잡도 평가 중 오류 발생, 기본값(medium) 사용")
            return "medium", progress

    def _call_tool(self, name: str, **kwargs) -> str:
        tool = self._tool_map.get(name)
        if tool is None:
            raise ValueError(f"'{name}' 도구를 찾을 수 없습니다.")
        func = getattr(tool, "func", None) or getattr(tool, "invoke")
        if callable(func):
            try:
                return func(**kwargs) if kwargs else func()
            except TypeError:
                return tool.invoke(kwargs if kwargs else None)
        return tool.invoke(kwargs if kwargs else None)

    def _validate_and_clean_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """메시지 목록에서 불완전한 tool call을 제거하여 검증합니다.
        
        Args:
            messages: 검증할 메시지 목록
            
        Returns:
            검증된 메시지 목록 (불완전한 tool call이 있는 AIMessage 제거됨)
        """
        if not messages:
            return messages
        
        # tool_call_id를 추적하여 완전한 쌍만 유지
        tool_call_to_ai_message: Dict[str, AIMessage] = {}  # {tool_call_id: AIMessage}
        tool_call_ids_with_response: set[str] = set()  # ToolMessage가 있는 tool_call_id
        
        # 첫 번째 패스: AIMessage와 ToolMessage 매핑
        for msg in messages:
            if isinstance(msg, AIMessage):
                tool_calls = getattr(msg, "tool_calls", None) or []
                if tool_calls:
                    for tc in tool_calls:
                        # tool_call 객체에서 id 추출
                        if isinstance(tc, dict):
                            tool_call_id = tc.get("id")
                        else:
                            tool_call_id = getattr(tc, "id", None)
                        if tool_call_id:
                            tool_call_to_ai_message[tool_call_id] = msg
            elif isinstance(msg, ToolMessage):
                tool_call_id = getattr(msg, "tool_call_id", None)
                if tool_call_id:
                    tool_call_ids_with_response.add(tool_call_id)
        
        # 두 번째 패스: 완전한 tool call만 가진 AIMessage만 유지
        cleaned: List[BaseMessage] = []
        seen_ai_messages: set[int] = set()  # 이미 추가한 AIMessage 추적 (id 기반)
        
        for msg in messages:
            if isinstance(msg, AIMessage):
                tool_calls = getattr(msg, "tool_calls", None) or []
                if tool_calls:
                    # 모든 tool_call에 ToolMessage가 있는지 확인
                    all_have_response = True
                    for tc in tool_calls:
                        if isinstance(tc, dict):
                            tool_call_id = tc.get("id")
                        else:
                            tool_call_id = getattr(tc, "id", None)
                        if tool_call_id and tool_call_id not in tool_call_ids_with_response:
                            all_have_response = False
                            break
                    
                    # 모든 tool_call에 ToolMessage가 있거나, tool_call_id가 없으면 추가
                    if all_have_response or not any(
                        (tc.get("id") if isinstance(tc, dict) else getattr(tc, "id", None))
                        for tc in tool_calls
                    ):
                        msg_id = id(msg)
                        if msg_id not in seen_ai_messages:
                            cleaned.append(msg)
                            seen_ai_messages.add(msg_id)
                    # 불완전한 tool_call이 있으면 제거 (추가하지 않음)
                else:
                    # tool_calls가 없으면 그냥 추가
                    cleaned.append(msg)
            elif isinstance(msg, ToolMessage):
                # ToolMessage는 항상 추가 (대응하는 AIMessage가 있으면 함께 유지됨)
                cleaned.append(msg)
            else:
                # 다른 타입의 메시지는 그냥 추가
                cleaned.append(msg)
        
        return cleaned

    def _invoke_executor(self, messages: List[BaseMessage], thread_id: str, intent: str) -> tuple[str, Optional[str]]:
        if self._executor_agent is None:
            raise RuntimeError("실행 에이전트가 초기화되지 않았습니다.")
        
        # 체크포인트에서 이전 메시지 로드
        existing_messages: List[BaseMessage] = []
        config = {"configurable": {"thread_id": thread_id}}
        
        try:
            # 그래프 인스턴스에서 체크포인트 상태 가져오기
            checkpoint_state = self._executor_agent.get_state(config)
            if checkpoint_state and checkpoint_state.values:
                existing_messages = checkpoint_state.values.get("messages", [])
        except Exception:
            # 체크포인트가 없거나 오류가 발생하면 빈 리스트 사용
            existing_messages = []
        
        # 이전 메시지 검증 및 정리 (불완전한 tool call 제거)
        existing_messages = self._validate_and_clean_messages(existing_messages)
        
        # 이전 메시지와 새 메시지 병합
        # SystemMessage는 한 번만 포함 (새 메시지에 있으면 새 것으로 교체)
        merged_messages: List[BaseMessage] = []
        system_message: Optional[SystemMessage] = None
        
        # 새 메시지에서 SystemMessage 추출
        for msg in messages:
            if isinstance(msg, SystemMessage):
                system_message = msg
                break
        
        # 이전 메시지에서 SystemMessage가 아닌 메시지만 추가
        for msg in existing_messages:
            if not isinstance(msg, SystemMessage):
                merged_messages.append(msg)
        
        # SystemMessage 추가 (새 것이 있으면 새 것으로, 없으면 이전 것 유지)
        if system_message:
            merged_messages.insert(0, system_message)
        else:
            # 이전 메시지에서 SystemMessage 찾기
            for msg in existing_messages:
                if isinstance(msg, SystemMessage):
                    merged_messages.insert(0, msg)
                    break
        
        # 새 HumanMessage 추가
        for msg in messages:
            if isinstance(msg, HumanMessage):
                merged_messages.append(msg)
        
        # 최종 병합된 메시지 검증
        merged_messages = self._validate_and_clean_messages(merged_messages)
        
        state: Dict[str, Any] = {
            "messages": merged_messages,
            "workspace": str(self._workspace_root),
            "conversation_id": thread_id,
            "intent": intent,
        }
        result = self._executor_agent.invoke(state, config=config)
        result_messages = result.get("messages", [])
        ai_messages = [msg for msg in result_messages if isinstance(msg, AIMessage)]
        if ai_messages:
            content = ai_messages[-1].content
            output = str(content) if content is not None else ""
        else:
            output = ""
        trace_id = result.get("run_id") or result.get("trace_id")
        return output, trace_id

    def _parse_plan_structure(self, plan_markdown: str) -> Dict[str, List[str]]:
        phases: Dict[str, List[str]] = {}
        current_phase: Optional[str] = None
        for line in plan_markdown.splitlines():
            stripped = line.strip()
            phase_match = re.match(r"^##\s*(.+)$", stripped)
            if phase_match:
                current_phase = phase_match.group(1).strip()
                phases.setdefault(current_phase, [])
                continue
            if current_phase and stripped.startswith("-"):
                content = re.sub(r"^\[[xX\s]\]\s*", "", stripped.lstrip("- ")).strip()
                if content:
                    phases[current_phase].append(content)
        return phases

    # 아래 메서드들은 기존 구현을 재사용합니다.

    def _run_plan_execution(
        self,
        conversation_id: str,
        session: PlanSession,
        plan_structure: Dict[str, List[str]],
    ) -> GraphResult:
        # Plan 실행 전 파일 변경사항 초기화
        clear_file_changes()
        
        progress: List[str] = ["▶️ Plan 실행을 시작합니다."]
        all_results: List[Dict[str, str]] = []
        trace_id: Optional[str] = None

        for index, (phase, tasks) in enumerate(plan_structure.items(), start=1):
            progress.append(f"🚀 Phase {index}: {phase} 실행을 시작합니다.")
            phase_results, phase_trace, phase_logs = self._execute_plan_phase(
                conversation_id, phase, tasks
            )
            progress.extend(phase_logs)
            all_results.extend(phase_results)
            if phase_trace:
                trace_id = phase_trace

        success_count = sum(1 for item in all_results if item.get("status") == "success")
        fail_count = sum(1 for item in all_results if item.get("status") == "failed")
        info_count = sum(1 for item in all_results if item.get("status") not in {"success", "failed"})

        summary_lines = [
            "Plan 실행을 완료했습니다.",
            f"총 Task: {len(all_results)}, 성공: {success_count}, 실패: {fail_count}, 정보: {info_count}",
            "자세한 진행 상황은 docs/Progress.md에서 확인할 수 있습니다.",
        ]

        if fail_count > 0:
            failed = []
            error_summary = []
            for item in all_results:
                if not item:
                    continue
                if item.get("status") == "failed":
                    task_name = self._safe_strip(item.get('task', ''))
                    error_reason_raw = item.get('error_reason') or item.get('details')
                    error_reason = self._safe_strip(error_reason_raw) or '원인 미상'
                    failed.append(f"- ❌ {task_name}: {error_reason}")
                    error_summary.append({
                        "task": task_name,
                        "error": error_reason,
                    })
            
            summary_lines.append("")
            summary_lines.append("❌ 실패한 Task 목록")
            summary_lines.extend(failed or ["(상세 정보 없음)"])
            summary_lines.append("")
            summary_lines.append("---")
            summary_lines.append("")
            summary_lines.append("🔧 오류 해결 방법:")
            summary_lines.append("")
            
            # 오류 유형별 해결 방법 제시
            has_strip_error = False
            has_413_error = False
            for item in all_results:
                if not item or item.get("status") != "failed":
                    continue
                error_reason_str = str(self._safe_strip(item.get("error_reason", "")))
                if "strip" in error_reason_str.lower() or "NoneType" in error_reason_str:
                    has_strip_error = True
                if "413" in error_reason_str or "entity too large" in error_reason_str.lower():
                    has_413_error = True
            
            if has_strip_error:
                summary_lines.append("- NoneType strip 오류: 서버에서 이미 수정되었습니다. Plan을 다시 실행해보세요.")
            if has_413_error:
                summary_lines.append("- 413 오류 (요청 크기 초과): Task가 너무 복잡하거나 많은 파일을 읽어야 합니다.")
                summary_lines.append("  → Plan을 더 작은 단위로 나누거나, 추상적인 Task를 제거해주세요.")
            
            summary_lines.append("")
            summary_lines.append("💡 해결 제안:")
            summary_lines.append("이 오류를 해결하기 위해 새로운 Plan을 생성할까요?")
            summary_lines.append("'해결해볼까요?' 또는 '네'라고 답변하시면 자동으로 해결 방법을 포함한 새로운 Plan을 생성합니다.")
            summary_lines.append("")
            summary_lines.append("또는 직접 Plan을 수정하려면 'Plan 수정: ...' 형태로 지침을 알려주시거나 `/plan` 명령을 사용하세요.")
            
            session.stage = "awaiting_revision"
        else:
            session.stage = "completed"

        session.updated_at = datetime.utcnow()
        self._plan_sessions[conversation_id] = session

        # 파일 변경사항 수집 및 diff 생성
        file_changes_list = []
        changes = get_file_changes()
        if changes:
            for file_path, (old_content, new_content) in changes.items():
                # None 값 처리
                old_content = old_content if old_content is not None else ""
                new_content = new_content if new_content is not None else ""
                # file_path도 안전하게 처리
                file_path = str(file_path) if file_path is not None else ""
                if not file_path:
                    continue
                
                try:
                    diff_hunks = generate_diff(old_content, new_content)
                    file_changes_list.append({
                        "file_path": file_path,
                        "old_content": old_content,
                        "new_content": new_content,
                        "diff": diff_hunks,
                    })
                except Exception as exc:
                    # diff 생성 실패 시 로그만 남기고 계속 진행
                    progress.append(f"⚠️ {file_path}의 diff 생성 중 오류: {exc}")

        return GraphResult(
            output="\n".join(summary_lines),
            conversation_id=conversation_id,
            trace_id=trace_id,
            task_results=all_results,
            progress_log=progress,
            file_changes=file_changes_list if file_changes_list else None,
        )

    def _execute_plan_phase(
        self,
        conversation_id: str,
        phase_key: str,
        tasks: List[str],
    ) -> tuple[List[Dict[str, str]], Optional[str], List[str]]:
        progress: List[str] = [
            f"📑 {phase_key}에 포함된 {len(tasks)}개의 Task를 실행합니다."
        ]
        task_results: List[Dict[str, str]] = []
        trace_id: Optional[str] = None
        total_tasks = len(tasks)
        phase_outline = "\n".join(f"  - {item}" for item in tasks) or "  - (Task 없음)"

        for index, task in enumerate(tasks, start=1):
            thread_id = f"{conversation_id}:{phase_key}:{index}"
            progress.append(f"🚀 {phase_key} — Task {index}/{total_tasks}: {task}")
            messages = [
                SystemMessage(content=DOC_CO_SYSTEM_PROMPT),
                HumanMessage(
                    content=dedent(
                        f"""
                        다음 Task를 수행합니다. 아래 안전 수칙을 반드시 준수하세요.

                        - Task: {task}
                        - 현재 Phase: {phase_key}
                        - Plan.md에 명시된 작업 범위와 파일만 수정합니다. 존재하지 않는 파일은 만들지 않습니다.
                        - Phase 전체 체크리스트:
{phase_outline}
                        - 파일을 수정하기 전에 `read_workspace_file`로 최신 내용을 확인하고 필요한 부분만 최소한으로 변경합니다.
                        - **코드 변경이 필요한 Task인 경우 반드시 `write_workspace_file` tool을 사용하여 실제로 파일을 수정해야 합니다.**
                        - 코드를 읽기만 하고 수정하지 않으면 작업이 완료된 것으로 간주되지 않습니다.
                        - 새 파일 생성이나 대규모 리팩터링은 Task에 명시된 경우에만 수행합니다.
                        - 변경 사항을 요약할 때 수정한 파일 경로와 핵심 변경 요점을 bullet 형식으로 정리합니다.
                        - 작업이 이미 완료되어 변경이 불필요하면 그 사실과 근거를 보고합니다.
                        
                        **중요: 문서화 작업 처리**
                        - Task에 "문서화", "기록", "정리", "문서 작성" 등의 키워드가 포함된 경우:
                          * `write_project_document` tool을 사용하여 Progress.md 파일에 작성합니다.
                          * filename으로는 반드시 `Progress.md`만 전달하세요 (경로 없이 파일명만).
                          * `docs/Progress.md`처럼 경로를 포함하지 마세요. tool이 자동으로 docs 폴더에 저장합니다.
                          * 다른 파일(예: README.md, 별도 문서)에 작성하지 마세요.
                          * Progress.md에 작성할 내용: Task에서 요청한 문서화 내용을 명확하게 기록합니다.
                        - 문서화 작업은 코드 변경 없이 Progress.md에만 기록하면 됩니다.
                        """
                    ).strip(),
                ),
            ]

            error_reason = None
            try:
                output, trace = self._invoke_executor(
                    messages, thread_id, intent="execute_phase"
                )
                detail = self._safe_strip(output)
                lowered = detail.lower()
                if not detail:
                    status = "info"
                elif any(
                    keyword in lowered
                    for keyword in ["실패", "오류", "error", "불가", "문제", "중단"]
                ):
                    status = "failed"
                    error_reason = detail  # 실패 이유 저장
                else:
                    status = "success"
            except Exception as exc:  # pylint: disable=broad-except
                detail = f"오류로 중단되었습니다: {exc}"
                status = "failed"
                error_reason = str(exc)  # 예외 메시지를 실패 이유로 저장
                trace = None
                progress.append(f"❌ {phase_key} — Task {index} 수행 중 오류: {exc}")

            summary_text = self._summarize_text(detail)
            stored_detail = summary_text or detail

            task_label = f"{phase_key} — {task}"
            task_results.append(
                {
                    "task": task_label,
                    "task_plain": self._safe_strip(task),
                    "status": status,
                    "details": stored_detail,
                    "error_reason": self._safe_strip(error_reason) if error_reason is not None else "",  # 실패 이유 추가 (None이면 빈 문자열)
                }
            )
            trace_id = trace or trace_id
            icon = "✅" if status == "success" else "⚠️" if status == "info" else "❌"
            display_line = f"{icon} {task_label}"
            if stored_detail:
                display_line = f"{display_line} — {stored_detail}"
            progress.append(display_line)

        self._append_progress_entry(phase_key, task_results)
        self._update_plan_checkboxes(phase_key, task_results)
        progress.append("☑️ Plan.md 체크박스를 갱신했습니다.")

        return task_results, trace_id, progress

    def _collect_workspace_summary(self, max_entries: int = 80) -> str:
        if not self._workspace_root:
            return ""

        entries: List[str] = []
        root_len = len(str(self._workspace_root))
        for current_root, dirs, files in os.walk(self._workspace_root):
            rel_root = current_root[root_len:].lstrip(os.sep) or "."
            depth = rel_root.count(os.sep)
            if depth > 2:
                continue
            entries.append(rel_root + "/")
            for file_name in sorted(files)[:20]:
                entries.append(os.path.join(rel_root, file_name))
                if len(entries) >= max_entries:
                    break
            if len(entries) >= max_entries:
                break
        return "\n".join(entries)

    def _read_plan_phases(self) -> Dict[str, List[str]]:
        if not self._workspace_root:
            return {}
        plan_path = self._workspace_root / "docs" / "Plan.md"
        if not plan_path.exists():
            return {}

        content = plan_path.read_text(encoding="utf-8")
        return self._parse_plan_structure(content)

    def _append_progress_entry(
        self,
        phase: str,
        task_results: Iterable[Dict[str, str]],
        note: str | None = None,
    ) -> None:
        if not self._workspace_root:
            return
        progress_path = self._workspace_root / "docs" / "Progress.md"
        progress_path.parent.mkdir(parents=True, exist_ok=True)

        lines: List[str] = []
        lines.append(f"## {phase} — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        for entry in task_results:
            if not entry:
                continue
            status = entry.get("status", "unknown")
            symbol = "✅" if status == "success" else "❌"
            detail = self._safe_strip(entry.get("details"))
            error_reason = self._safe_strip(entry.get("error_reason"))
            task_name = self._safe_strip(entry.get("task", ""))
            lines.append(f"- {symbol} {task_name}")
            if error_reason:
                lines.append(f"  - ❌ 실패 이유: {error_reason}")
            elif detail:
                lines.append(f"  - {detail}")
        if note:
            lines.append("")
            lines.append(note)
        lines.append("\n")

        with progress_path.open("a", encoding="utf-8") as progress_file:
            progress_file.write("\n".join(lines))

    def _extract_phase_identifier(self, text: str) -> str:
        match = re.search(r"phase\s*(\d+)", text, flags=re.IGNORECASE)
        if match:
            return f"Phase {match.group(1)}"
        match = re.search(r"(\d+)단계", text)
        if match:
            return f"Phase {match.group(1)}"
        phases = self._read_plan_phases()
        return next(iter(phases.keys()), "Phase 1")

    @staticmethod
    def _ensure_text(message: BaseMessage | str) -> str:
        if isinstance(message, BaseMessage):
            content = getattr(message, "content", "")
            return content if isinstance(content, str) else str(content)
        return str(message)

    @staticmethod
    def _summarize_text(text: str, max_length: int = 140) -> str:
        stripped = text.strip()
        if not stripped:
            return ""
        lines = [line.strip() for line in stripped.splitlines() if line.strip()]
        if not lines:
            return ""
        summary = lines[0]
        if len(summary) > max_length:
            summary = summary[: max_length - 1] + "…"
        return summary

    def _update_plan_checkboxes(
        self,
        phase_key: str,
        task_results: Iterable[Dict[str, str]],
    ) -> None:
        if not self._workspace_root:
            return
        plan_path = self._workspace_root / "docs" / "Plan.md"
        if not plan_path.exists():
            return

        def _normalize(text: str) -> str:
            normalized = text.replace("—", "-").strip()
            if "-" in normalized:
                parts = normalized.split("-", 1)
                if parts[0].strip().lower().startswith("phase"):
                    normalized = parts[1].strip()
            normalized = re.sub(r"\s+", " ", normalized)
            return normalized.lower()

        result_map = {}
        for entry in task_results:
            raw = entry.get("task_plain") or entry.get("task", "")
            key = _normalize(raw)
            if key:
                result_map[key] = entry.get("status", "unknown")
        lines = plan_path.read_text(encoding="utf-8").splitlines()
        updated_lines: List[str] = []
        current_phase: Optional[str] = None

        for line in lines:
            stripped = line.strip()
            phase_match = re.match(r"^##\s*(.+)$", stripped)
            if phase_match:
                current_phase = phase_match.group(1).strip()
                updated_lines.append(line)
                continue

            if current_phase == phase_key and stripped.startswith("-"):
                bullet_prefix = line[: line.index("-")] if "-" in line else ""
                content = stripped.lstrip("- ")
                content_plain = re.sub(r"^\[[xX\s]\]\s*", "", content).strip()
                status = result_map.get(_normalize(content_plain))
                if status:
                    checkbox = "[x]" if status == "success" else "[ ]"
                    updated_lines.append(f"{bullet_prefix}- {checkbox} {content_plain}")
                    continue
            updated_lines.append(line)

        plan_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")


graph_runner = GraphRunner()

