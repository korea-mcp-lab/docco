import asyncio
import json
from typing import List, Dict, Annotated, TypedDict

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
    AIMessage,
    SystemMessage,
)
from langchain_openai import ChatOpenAI

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt, Command

from pydantic import BaseModel

# ---------------------------------------------------------------
# Tools
# ---------------------------------------------------------------
from app.core.agents.tools.fetch_tools import FETCH_TOOLS, FETCH_AGENT_DESCRIPTION
from app.core.agents.tools.send_tools import SEND_TOOLS, SEND_AGENT_DESCRIPTION
from app.core.agents.tools.create_tools import CREATE_TOOLS, CREATE_AGENT_DESCRIPTION
from app.core.agents.tools.common_tools import COMMON_AGENT_DESCRIPTION
from app.core.agents.tools.analyze_tools import ANALYZE_AGENT_DESCRIPTION

from app.core.agents.sync_agent import sync_notion_to_database
from app.core.agents.rag_agent import rag_agent_tool

from app.core.config import settings
from app.models.tokens import TokenSource


# ---------------------------------------------------------------
# AgentConfig
# ---------------------------------------------------------------
class AgentConfig(BaseModel):
    messages: List[BaseMessage]
    thread_id: int | str
    user_id: int
    team_id: int
    api_tokens: Dict[TokenSource, str]


# ---------------------------------------------------------------
# StateModel
# ---------------------------------------------------------------
class SupervisorState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    next_agent: str
    context: dict


# ---------------------------------------------------------------
# Supervisor
# ---------------------------------------------------------------
class Supervisor:
    def __init__(self):

        # Router LLM (에이전트 선택)
        self.router_llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
            temperature=0,
        )

        # 워커 LLM (Fetch / Common / Analyze / Create 에서 사용)
        self.worker_llm = ChatOpenAI(
            model=settings.OPENAI_MODEL,
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_API_BASE,
            temperature=0,
        )

        # Interrupt를 쓰려면 반드시 checkpointer 필수
        self.checkpointer = MemorySaver()

        self.supervisor_prompt = """당신은 Multi-Agent 시스템의 Router입니다.
사용자의 요청을 읽고 아래 중에서 어떤 에이전트로 보낼지 JSON 형식으로 답하세요.

- fetch: Slack/Discord/GitHub/Jira/Notion 조회
- send: Slack/Discord/Mattermost 전송
- create: Jira/GitHub/Notion 생성
- sync: Notion → DB 동기화
- rag: 문서 기반 지식 검색
- common: 일반 대화
- analyze: 긴 텍스트 분석 & 요약

출력 예시:
{"next_agent": "fetch"}
"""

        self.graph = self._build_graph()

    # ---------------------------------------------------------------
    # Helper: tools 리스트에서 이름으로 tool 찾아 호출
    # ---------------------------------------------------------------
    async def _call_tool_by_name(self, tools: List, name: str, args: dict):
        for t in tools:
            if getattr(t, "name", "") == name:
                # async tool / sync tool 모두 대응
                if hasattr(t, "ainvoke"):
                    return await t.ainvoke(args)
                else:
                    return t.invoke(args)
        raise ValueError(f"Tool '{name}' not found in tools list.")

    # ---------------------------------------------------------------
    # Router
    # ---------------------------------------------------------------
    def _supervisor_node(self, state: SupervisorState) -> SupervisorState:
        last_msg = state["messages"][-1]
        user_msg = last_msg.content

        routing = self.router_llm.invoke(
            [
                SystemMessage(content=self.supervisor_prompt),
                HumanMessage(content=user_msg),
            ]
        )

        try:
            result = json.loads(routing.content)
            state["next_agent"] = result.get("next_agent", "common")
        except Exception:
            state["next_agent"] = "common"

        return state

    # ---------------------------------------------------------------
    # Common Agent (LLM only)
    # ---------------------------------------------------------------
    def _common_node(self, state: SupervisorState):

        reply = self.worker_llm.invoke(
            [
                SystemMessage(content=COMMON_AGENT_DESCRIPTION),
                state["messages"][-1],
            ]
        )

        state["messages"].append(AIMessage(content=reply.content))
        state["next_agent"] = "final"
        return state

    # ---------------------------------------------------------------
    # Analyze Agent (LLM only)
    # ---------------------------------------------------------------
    def _analyze_node(self, state: SupervisorState):

        reply = self.worker_llm.invoke(
            [
                SystemMessage(content=ANALYZE_AGENT_DESCRIPTION),
                state["messages"][-1],
            ]
        )

        state["messages"].append(AIMessage(content=reply.content))
        state["next_agent"] = "final"
        return state

    # ---------------------------------------------------------------
    # Fetch Agent (LLM → Tool) - interrupt 없이 사용
    # ---------------------------------------------------------------
    def _fetch_graph(self):

        # tools-aware LLM
        llm_with_tools = self.worker_llm.bind_tools(FETCH_TOOLS)

        def llm_node(state: SupervisorState):
            reply = llm_with_tools.invoke(state["messages"])
            state["messages"].append(reply)
            return state

        fetch_graph = StateGraph(SupervisorState)
        fetch_graph.add_node("llm", llm_node)
        fetch_graph.add_node("tools", ToolNode(FETCH_TOOLS))

        fetch_graph.add_edge(START, "llm")
        fetch_graph.add_edge("llm", "tools")
        fetch_graph.add_edge("tools", END)

        return fetch_graph.compile(checkpointer=self.checkpointer)

    # ---------------------------------------------------------------
    # Send Agent (confirm → tools)  🔥 LLM 없이 바로 Tool 실행
    # ---------------------------------------------------------------
    def _send_graph(self):
        """
        SendAgent:
        - interrupt()로 사용자 승인 요청
        - 승인 시 LLM 없이 곧바로 SEND_TOOLS 실행
        - 플랫폼/툴 선택은 간단한 키워드 매핑으로 처리 (discord/slack/mattermost 등)
        """

        def confirm_node(state: SupervisorState):
            user_msg = state["messages"][-1].content

            answer = interrupt(
                f"[SendAgent 요청]\n"
                f"다음 내용을 전송하려고 합니다:\n\n"
                f"{user_msg}\n\n"
                f"정말 전송할까요? (네/아니오)"
            )

            text = str(answer).strip().lower()
            approved_keywords = ["네", "예", "yes", "y", "ok", "okay", "응", "승인"]

            if text in approved_keywords:
                state["context"]["approved"] = True
            else:
                state["context"]["approved"] = False
                state["messages"].append(
                    AIMessage(content="❌ SendAgent: 전송 요청이 취소되었습니다.")
                )

            return state

        async def tools_node(state: SupervisorState):
          # 승인 안 되었으면 아무 것도 안 함
          if not state["context"].get("approved"):
              return state

          user_msg = state["messages"][-1].content
          lower = user_msg.lower()
          team_id = state["context"].get("team_id", 1)

          # ---------------------------------------------------
          # 1) 플랫폼 키워드 매핑 정의
          # ---------------------------------------------------
          # 실제 도구 이름 기준 (SEND_TOOLS에 등록된 이름과 일치해야 함)
          platform_keywords = {
              "discord_send_message": [
                  "디스코드", "discord", "디코"
              ],
              "slack_send_message": [
                  "슬랙", "slack", "Slack"
              ],
              "mattermost_send_message": [
                  "매터모스트", "mattermost", "매모"
              ],
          }

          # "모두", "전부", "둘 다", "all" 등 브로드캐스트 키워드
          broadcast_keywords = ["모두", "전부", "전체", "all", "둘다", "둘 다", "다 보내", "다 보내줘", "모든"]

          selected_tools: list[str] = []

          # ---------------------------------------------------
          # 2) 브로드캐스트(전체 전송)인지 먼저 감지
          # ---------------------------------------------------
          is_broadcast = any(
              kw in user_msg or kw in lower for kw in broadcast_keywords
          )

          if is_broadcast:
              # 모든 플랫폼에 전송
              selected_tools = list(platform_keywords.keys())
          else:
              # ---------------------------------------------------
              # 3) 문장 안에 등장하는 플랫폼들을 모두 수집
              # ---------------------------------------------------
              for tool_name, keywords in platform_keywords.items():
                  if any(kw in user_msg or kw in lower for kw in keywords):
                      selected_tools.append(tool_name)

          # ---------------------------------------------------
          # 4) 아무 플랫폼도 못 찾았으면 기본값 설정
          # ---------------------------------------------------
          if not selected_tools:
              # 기본은 Discord 하나만, 혹은 원하는 기본값으로 변경 가능
              selected_tools = ["discord_send_message"]

          # 혹시라도 SEND_TOOLS에 없는 이름이 들어갔으면 필터링
          valid_tool_names = {t.name for t in SEND_TOOLS}
          selected_tools = [t for t in selected_tools if t in valid_tool_names]

          if not selected_tools:
              state["messages"].append(
                  AIMessage(
                      content="❌ SendAgent: 사용 가능한 전송 도구를 찾지 못했습니다. 설정을 확인해주세요."
                  )
              )
              return state

          # ---------------------------------------------------
          # 5) message 내용 추출 (따옴표 안 텍스트 우선 사용)
          # ---------------------------------------------------
          message_text = user_msg
          if '"' in user_msg:
              try:
                  first = user_msg.index('"') + 1
                  last = user_msg.rindex('"')
                  if last > first:
                      message_text = user_msg[first:last]
              except ValueError:
                  pass

          # ---------------------------------------------------
          # 6) 선택된 모든 도구에 순차 전송
          # ---------------------------------------------------
          results = []
          for tool_name in selected_tools:
              try:
                  result = await self._call_tool_by_name(
                      SEND_TOOLS,
                      tool_name,
                      {"team_id": team_id, "message": message_text},
                  )
                  results.append(f"- {tool_name}: {str(result)}")
              except Exception as e:
                  results.append(f"- {tool_name}: ❌ Tool 실행 중 오류 - {e}")

          # ---------------------------------------------------
          # 7) 결과를 한 번에 메시지로 추가
          # ---------------------------------------------------
          state["messages"].append(
              AIMessage(
                  content="[SendAgent 결과]\n" + "\n".join(results)
              )
          )

          return state


        g = StateGraph(SupervisorState)
        g.add_node("confirm", confirm_node)
        g.add_node("tools", tools_node)

        g.add_edge(START, "confirm")
        g.add_edge("confirm", "tools")
        g.add_edge("tools", END)

        return g.compile(checkpointer=self.checkpointer)

    # ---------------------------------------------------------------
    # Create Agent (여기는 일단 예전처럼 LLM+Tool 유지 / 필요 시 동일 패턴으로 변경)
    # ---------------------------------------------------------------
    def _create_graph(self):
        """
        CreateAgent:
        - 현재는 LLM → CREATE_TOOLS 패턴 유지
        - 원하면 SendAgent처럼 confirm → tools 구조로 쉽게 바꿀 수 있음
        """
        llm_with_tools = self.worker_llm.bind_tools(CREATE_TOOLS)

        def llm_node(state: SupervisorState):
            reply = llm_with_tools.invoke(
                [
                    SystemMessage(content=CREATE_AGENT_DESCRIPTION),
                    state["messages"][-1],
                ]
            )
            state["messages"].append(reply)
            return state

        create_graph = StateGraph(SupervisorState)
        create_graph.add_node("llm", llm_node)
        create_graph.add_node("tools", ToolNode(CREATE_TOOLS))

        create_graph.add_edge(START, "llm")
        create_graph.add_edge("llm", "tools")
        create_graph.add_edge("tools", END)

        return create_graph.compile(checkpointer=self.checkpointer)

    # ---------------------------------------------------------------
    # Sync Agent
    # ---------------------------------------------------------------
    def _sync_node(self, state: SupervisorState):
        try:
            result = sync_notion_to_database.invoke({})
        except Exception as e:
            result = str(e)

        state["messages"].append(AIMessage(content=f"[SyncAgent]\n{result}"))
        state["next_agent"] = "final"
        return state

    # ---------------------------------------------------------------
    # RAG Agent
    # ---------------------------------------------------------------
    def _rag_node(self, state: SupervisorState):
        query = state["messages"][-1].content
        try:
            result = rag_agent_tool.invoke({"query": query})
        except Exception as e:
            result = str(e)

        state["messages"].append(AIMessage(content=f"[RAGAgent]\n{result}"))
        state["next_agent"] = "final"
        return state

    # ---------------------------------------------------------------
    # build_graph (Supervisor + SubGraphs)
    # ---------------------------------------------------------------
    def _build_graph(self):

        graph = StateGraph(SupervisorState)

        graph.add_node("supervisor", self._supervisor_node)
        graph.add_node("common", self._common_node)
        graph.add_node("analyze", self._analyze_node)
        graph.add_node("sync", self._sync_node)
        graph.add_node("rag", self._rag_node)
        graph.add_node("final", lambda s: s)

        # SubGraphs
        graph.add_node("fetch", self._fetch_graph())
        graph.add_node("send", self._send_graph())
        graph.add_node("create", self._create_graph())

        graph.add_edge(START, "supervisor")

        graph.add_conditional_edges(
            "supervisor",
            lambda s: s["next_agent"],
            {
                "fetch": "fetch",
                "send": "send",
                "create": "create",
                "common": "common",
                "analyze": "analyze",
                "sync": "sync",
                "rag": "rag",
                "final": "final",
            },
        )

        graph.add_edge("fetch", "final")
        graph.add_edge("send", "final")
        graph.add_edge("create", "final")

        return graph.compile(checkpointer=self.checkpointer)

    # ---------------------------------------------------------------
    # High-level 실행 함수 (interrupt 처리 포함)
    # ---------------------------------------------------------------
    async def run_with_interrupts(self, config: AgentConfig) -> SupervisorState:
        """
        1회 사용자 질문에 대해:
        - 그래프 실행
        - interrupt 발생 시 사용자에게 질문을 보여주고 입력 받음
        - Command(resume=...)로 계속 실행
        - 최종 state 반환
        """

        thread_config = {
            "configurable": {
                "thread_id": config.thread_id,
                "user_id": config.user_id,
                "team_id": config.team_id,
                "api_tokens": config.api_tokens,
            }
        }

        # 최초 실행: 입력 state
        state: SupervisorState = {
            "messages": config.messages,
            "next_agent": "supervisor",
            "context": {
                "team_id": config.team_id,  # SendAgent에서 사용
            },
        }

        # 1차 실행
        result = await self.graph.ainvoke(state, thread_config)

        # interrupt 루프
        while "__interrupt__" in result:
            interrupts = result["__interrupt__"]
            last_interrupt = interrupts[-1]
            prompt = getattr(last_interrupt, "value", str(last_interrupt))

            print("\n[승인 필요] 아래 요청을 확인해주세요:\n")
            print(prompt)
            user_reply = input("\n👉 승인 / 응답을 입력하세요: ").strip()

            # resume 값 전달
            result = await self.graph.ainvoke(
                Command(resume=user_reply),
                thread_config,
            )

        return result


# ---------------------------------------------------------------
super_visor = Supervisor()


# ============================================================
# 🖥️ CLI Runner
# ============================================================
async def main():
    print("=" * 60)
    print("🤖 LangGraph Multi-Agent Supervisor (Interrupt + SendAgent 직통 Tool)")
    print("=" * 60)
    print("종료하려면 'quit', 'exit', 'q'를 입력하세요.\n")

    current_chatroom_id = 111
    current_user_id = 123
    current_team_id = 1

    current_api_tokens = {
        TokenSource.NOTION: "DUMMY_NOTION_TOKEN",
        TokenSource.MATTERMOST: "DUMMY_MATTERMOST_TOKEN",
    }

    while True:
        try:
            user_input = input("💬 질문: ").strip()

            if user_input.lower() in ["quit", "exit", "q", "종료"]:
                print("\n👋 종료합니다.")
                break

            if not user_input:
                print("⚠️ 질문을 입력하세요.\n")
                continue

            config = AgentConfig(
                messages=[HumanMessage(content=user_input)],
                thread_id=current_chatroom_id,  # 동일 thread_id면 대화 맥락 유지
                user_id=current_user_id,
                team_id=current_team_id,
                api_tokens=current_api_tokens,
            )

            print("\n🤖 답변:\n")

            final_state = await super_visor.run_with_interrupts(config)

            # 최종 메시지들 중 마지막 AIMessage 출력
            msgs = final_state["messages"]
            ai_msgs = [m for m in msgs if isinstance(m, AIMessage)]
            if ai_msgs:
                print(ai_msgs[-1].content)
            else:
                print("⚠️ AI 응답이 없습니다.")

            print("\n" + "-" * 60 + "\n")

        except KeyboardInterrupt:
            print("\n👋 종료합니다.")
            break
        except Exception as e:
            print(f"\n❌ 오류 발생: {e}\n")


# ============================================================
# Python Entry
# ============================================================
if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 강제 종료됨")
