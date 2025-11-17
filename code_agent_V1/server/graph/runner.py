"""LangGraph 실행 래퍼."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
import json
import os
from pathlib import Path
import re
from textwrap import dedent
from typing import Any, Dict, Iterable, List, Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from server.config import Settings
from server.graph.state import DoccoState
from server.graph.agent import DOC_CO_SYSTEM_PROMPT, build_docco_graph
from server.tools import build_workspace_tools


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
                if any(keyword in lowered for keyword in cancel_keywords):
                    session.stage = "completed"
                    session.updated_at = datetime.utcnow()
                    self._plan_sessions[conversation_id] = session
                    return GraphResult(
                        output="실패한 Task를 유지한 채 Plan 흐름을 종료합니다. 필요하면 `/plan` 명령으로 새 Plan을 시작할 수 있습니다.",
                        conversation_id=conversation_id,
                        progress_log=["🛑 Plan 재작성 없이 종료했습니다."],
                    )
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
                        - 새 파일 생성이나 대규모 리팩터링은 Task에 명시된 경우에만 수행합니다.
                        - 변경 사항을 요약할 때 수정한 파일 경로와 핵심 변경 요점을 bullet 형식으로 정리합니다.
                        - 작업이 이미 완료되어 변경이 불필요하면 그 사실과 근거를 보고합니다.
                        """
                    ).strip()
                ),
            ]

            output, trace = self._invoke_executor(messages, thread_id, intent="execute_phase")
            detail = output.strip()
            lowered = detail.lower()
            if not detail:
                status = "info"
            elif any(keyword in lowered for keyword in ["실패", "오류", "error", "불가", "문제", "중단"]):
                status = "failed"
            else:
                status = "success"
            task_label = f"{phase_key} — {task}"
            task_results.append(
                {
                    "task": task_label,
                    "task_plain": task.strip(),
                    "status": status,
                    "details": detail,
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
        detail = output.strip() or "프로젝트 템플릿 생성을 완료했습니다."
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
        detail = output.strip() or "워크스페이스 구조 분석을 완료했습니다."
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
        detail = output.strip() or "요청을 처리했습니다. 추가 질문이 있으면 말씀해주세요."
        state.setdefault("metadata", {})["response_text"] = detail
        state["metadata"]["trace_id"] = trace_id
        state["task_results"] = []
        progress.append("✅ 일반 대화가 완료되었습니다.")
        return state

    # ------------------------------------------------------------------
    # 헬퍼 메서드
    # ------------------------------------------------------------------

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
            plan_markdown, plan_structure, generation_progress = self._create_plan_documents(goal)
            progress.extend(generation_progress)
        except Exception as exc:  # pylint: disable=broad-except
            self._plan_sessions.pop(conversation_id, None)
            progress.append(f"❌ Plan 생성 중 오류: {exc}")
            return GraphResult(
                output="Plan 생성 중 오류가 발생했습니다. `/plan` 명령으로 다시 시도해주세요.",
                conversation_id=conversation_id,
                progress_log=progress,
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
            plan_markdown, plan_structure, generation_progress = self._create_plan_documents(combined_goal)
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
    ) -> tuple[str, Dict[str, List[str]], List[str]]:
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

        safe_spec = spec_content.replace("{", "{{").replace("}", "}}")
        plan_prompt = dedent(
            f"""
            아래는 최신 Spec 내용입니다:
            {safe_spec}

            위 Spec과 사용자 목표를 달성하기 위한 실행 계획 Plan.md를 작성하세요.
            - Phase는 최소 2개, 최대 5개로 구성합니다.
            - 각 Phase는 3~5개의 체크리스트 Task로 구성합니다.
            - 실제로 확인한 작업만 포함하고, 불확실한 Task는 "확인 필요"로 표시합니다.
            - Markdown으로 작성하며 `## Phase n` 형식을 사용하세요.
            - Task는 워크스페이스에 존재하는 파일/폴더 또는 Spec에 명시된 새 리소스만 다룹니다.
            - 새 파일이나 디렉터리 생성이 필요한 경우, Spec에서 확인된 경우에만 Task로 포함하고 생성 위치를 명확히 기재합니다.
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
        return plan_content, plan_structure, progress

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
        
        state: Dict[str, Any] = {
            "messages": merged_messages,
            "workspace": str(self._workspace_root),
            "conversation_id": thread_id,
            "intent": intent,
        }
        result = self._executor_agent.invoke(state, config=config)
        result_messages = result.get("messages", [])
        ai_messages = [msg for msg in result_messages if isinstance(msg, AIMessage)]
        output = ai_messages[-1].content if ai_messages else ""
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
            failed = [
                f"- ❌ {item.get('task', '')}: {item.get('details') or '원인 미상'}"
                for item in all_results
                if item.get("status") == "failed"
            ]
            summary_lines.append("")
            summary_lines.append("❌ 실패한 Task 목록")
            summary_lines.extend(failed or ["(상세 정보 없음)"])
            summary_lines.append("")
            summary_lines.append(
                "Plan.md가 업데이트 되었습니다. 확인하고 실패한 태스크를 점검해주세요."
            )
            summary_lines.append(
                "Plan을 다시 정리하려면 'Plan 수정: ...' 형태로 지침을 알려주시거나 `/plan` 명령을 사용하세요."
            )
            session.stage = "awaiting_revision"
        else:
            session.stage = "completed"

        session.updated_at = datetime.utcnow()
        self._plan_sessions[conversation_id] = session

        return GraphResult(
            output="\n".join(summary_lines),
            conversation_id=conversation_id,
            trace_id=trace_id,
            task_results=all_results,
            progress_log=progress,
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
                        - 새 파일 생성이나 대규모 리팩터링은 Task에 명시된 경우에만 수행합니다.
                        - 변경 사항을 요약할 때 수정한 파일 경로와 핵심 변경 요점을 bullet 형식으로 정리합니다.
                        - 작업이 이미 완료되어 변경이 불필요하면 그 사실과 근거를 보고합니다.
                        """
                    ).strip(),
                ),
            ]

            try:
                output, trace = self._invoke_executor(
                    messages, thread_id, intent="execute_phase"
                )
                detail = output.strip()
                lowered = detail.lower()
                if not detail:
                    status = "info"
                elif any(
                    keyword in lowered
                    for keyword in ["실패", "오류", "error", "불가", "문제", "중단"]
                ):
                    status = "failed"
                else:
                    status = "success"
            except Exception as exc:  # pylint: disable=broad-except
                detail = f"오류로 중단되었습니다: {exc}"
                status = "failed"
                trace = None
                progress.append(f"❌ {phase_key} — Task {index} 수행 중 오류: {exc}")

            summary_text = self._summarize_text(detail)
            stored_detail = summary_text or detail

            task_label = f"{phase_key} — {task}"
            task_results.append(
                {
                    "task": task_label,
                    "task_plain": task.strip(),
                    "status": status,
                    "details": stored_detail,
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
            status = entry.get("status", "unknown")
            symbol = "✅" if status == "success" else "❌"
            detail = entry.get("details", "").strip()
            lines.append(f"- {symbol} {entry.get('task', '')}")
            if detail:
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

