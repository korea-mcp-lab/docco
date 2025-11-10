"""
Supervisor Agent - 최상위 라우팅 및 조율 에이전트
사용자 요청을 분석하고 적절한 전문 에이전트로 라우팅
복잡한 멀티스텝 작업을 계획하고 실행
"""
import os
from typing import Literal, TypedDict, Annotated, List, Dict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain.chat_models.base import init_chat_model
from dotenv import load_dotenv
import json

load_dotenv()

# ============================================================
# State 정의
# ============================================================
class SupervisorState(TypedDict):
    """Supervisor Agent의 상태"""
    messages: Annotated[list, add_messages]
    original_request: str  # 원본 요청
    execution_plan: List[Dict]  # 실행 계획
    current_step: int  # 현재 실행 단계
    step_results: List[Dict]  # 각 단계 결과
    next_agent: str  # 다음 에이전트
    final_response: str  # 최종 응답


# ============================================================
# Supervisor Agent 로직
# ============================================================
SUPERVISOR_PLANNING_PROMPT = """당신은 사용자 요청을 분석하고 실행 계획을 수립하는 Planning Agent입니다.

**사용 가능한 도구:**
- **slack_get_messages**: Slack 채널의 메시지 조회
- **discord_send_message**: Discord에 메시지 전송
- **notion_search**: Notion 문서 검색
- **notion_create_page**: Notion 페이지 생성
- **github_create_issue**: GitHub 이슈 생성
- **jira_create_issue**: Jira 이슈 생성
- **summarize**: 텍스트 요약
- **analyze**: 내용 분석

**작업 분해 규칙:**
1. 복잡한 요청을 단순한 단계로 분해
2. 각 단계는 하나의 명확한 작업만 수행
3. 이전 단계의 결과를 다음 단계에서 활용
4. 순차적으로 실행 가능하도록 정렬

**예시:**
요청: "슬랙 backend 채널의 내용을 요약해서 디스코드 채널에 요약 내용을 전송해주세요"

실행 계획:
[
  {
    "step": 1,
    "action": "slack_get_messages",
    "params": {"channel": "backend"},
    "description": "Slack backend 채널의 메시지 조회"
  },
  {
    "step": 2,
    "action": "summarize",
    "params": {"input_from_step": 1},
    "description": "조회된 메시지 내용 요약"
  },
  {
    "step": 3,
    "action": "discord_send_message",
    "params": {"message_from_step": 2},
    "description": "요약 내용을 Discord에 전송"
  }
]

사용자 요청을 분석하고 JSON 형식의 실행 계획을 반환하세요."""


def create_reasoning_supervisor():
    """생각하는 Supervisor Agent 생성"""
    
    # LLM 초기화
    model = init_chat_model(
        os.getenv("OPENAI_MODEL", "gpt-4o"),
        model_provider=os.getenv("MODEL_PROVIDER", "openai"),
        temperature=0
    )
    
    # 1. 요청 분석 및 계획 수립 노드
    def plan_execution(state: SupervisorState) -> SupervisorState:
        """사용자 요청을 분석하고 실행 계획 수립"""
        messages = state["messages"]
        original_request = messages[-1].content if messages else ""
        
        print(f"\n🧠 [Planning] 요청 분석 중: {original_request[:100]}...")
        
        # LLM에게 실행 계획 요청
        planning_prompt = f"""{SUPERVISOR_PLANNING_PROMPT}

사용자 요청: {original_request}

위 요청을 실행 가능한 단계로 분해하고 JSON 형식으로 반환하세요."""
        
        response = model.invoke([SystemMessage(content=planning_prompt)])
        
        try:
            # JSON 파싱
            plan_text = response.content
            # JSON 부분만 추출
            start = plan_text.find('[')
            end = plan_text.rfind(']') + 1
            if start >= 0 and end > start:
                plan_json = plan_text[start:end]
                execution_plan = json.loads(plan_json)
            else:
                # 폴백: 단일 단계 계획
                execution_plan = [{
                    "step": 1,
                    "action": "mcp_create_agent",
                    "params": {},
                    "description": original_request
                }]
        except Exception as e:
            print(f"⚠️ 계획 파싱 실패: {e}, 단일 단계로 처리")
            execution_plan = [{
                "step": 1,
                "action": "mcp_create_agent",
                "params": {},
                "description": original_request
            }]
        
        print(f"📋 실행 계획 ({len(execution_plan)} 단계):")
        for step in execution_plan:
            print(f"  {step['step']}. {step['action']}: {step['description']}")
        
        return {
            **state,
            "original_request": original_request,
            "execution_plan": execution_plan,
            "current_step": 0,
            "step_results": [],
            "next_agent": "execute_step"
        }
    
    # 2. 단계별 실행 노드
    async def execute_step(state: SupervisorState) -> SupervisorState:
        """현재 단계 실행"""
        execution_plan = state["execution_plan"]
        current_step = state["current_step"]
        step_results = state["step_results"]
        
        if current_step >= len(execution_plan):
            # 모든 단계 완료
            return {
                **state,
                "next_agent": "synthesize_response"
            }
        
        step_info = execution_plan[current_step]
        action = step_info["action"]
        params = step_info["params"]
        
        print(f"\n⚡ [Step {current_step + 1}/{len(execution_plan)}] {action}: {step_info['description']}")
        
        result = None
        
        # 이전 단계 결과 참조
        if "input_from_step" in params:
            prev_step = params["input_from_step"] - 1
            if prev_step < len(step_results):
                params["input"] = step_results[prev_step]["output"]
        
        if "message_from_step" in params:
            prev_step = params["message_from_step"] - 1
            if prev_step < len(step_results):
                params["message"] = step_results[prev_step]["output"]
        
        # 액션 실행
        if action == "slack_get_messages":
            from tool.slack_tools import slack_list_channels
            # 실제로는 메시지 조회 도구 사용
            result = f"Slack #{params.get('channel', 'backend')} 채널의 메시지:\n[메시지 내용 샘플]"
        
        elif action == "summarize":
            # LLM을 사용한 요약
            input_text = params.get("input", "")
            summary_prompt = f"다음 내용을 3-5줄로 요약해주세요:\n\n{input_text}"
            summary_response = model.invoke([SystemMessage(content=summary_prompt)])
            result = summary_response.content
        
        elif action == "discord_send_message":
            from tool.discord_tools import discord_send_message
            message = params.get("message", "")
            send_result = discord_send_message.invoke({"message": message})
            result = send_result
        
        elif action == "mcp_create_agent":
            # MCP 에이전트 실행
            from agent_V3.agent.agent_factory import create_dynamic_agent
            
            request = step_info["description"]
            agent, _, _ = await create_dynamic_agent(request)
            
            inputs = {"messages": [{"role": "user", "content": request}]}
            config = {"configurable": {"thread_id": f"supervisor_step_{current_step}"}}
            
            result_messages = []
            async for chunk in agent.astream(inputs, config=config, stream_mode="values"):
                if "messages" in chunk:
                    result_messages = chunk["messages"]
            
            result = result_messages[-1].content if result_messages else "실행 완료"
        
        else:
            result = f"알 수 없는 액션: {action}"
        
        print(f"✅ 결과: {str(result)[:200]}...")
        
        # 결과 저장
        step_results.append({
            "step": current_step + 1,
            "action": action,
            "output": result
        })
        
        return {
            **state,
            "step_results": step_results,
            "current_step": current_step + 1,
            "next_agent": "execute_step"  # 다음 단계로
        }
    
    # 3. 응답 합성 노드
    def synthesize_response(state: SupervisorState) -> SupervisorState:
        """모든 단계 결과를 종합하여 최종 응답 생성"""
        step_results = state["step_results"]
        original_request = state["original_request"]
        
        print(f"\n🎯 [Synthesis] 최종 응답 생성 중...")
        
        # 결과 요약
        results_summary = "\n\n".join([
            f"**단계 {r['step']}** ({r['action']}):\n{r['output']}"
            for r in step_results
        ])
        
        synthesis_prompt = f"""다음은 사용자 요청에 대한 단계별 실행 결과입니다.

원본 요청: {original_request}

실행 결과:
{results_summary}

위 결과를 바탕으로 사용자에게 전달할 최종 응답을 작성하세요. 
각 단계에서 무엇을 했고, 최종 결과가 무엇인지 명확하게 설명하세요."""
        
        response = model.invoke([SystemMessage(content=synthesis_prompt)])
        final_response = response.content
        
        print(f"✨ 최종 응답: {final_response[:200]}...")
        
        return {
            **state,
            "final_response": final_response,
            "messages": [AIMessage(content=final_response)],
            "next_agent": "end"
        }
    
    # 라우팅 함수
    def route_next(state: SupervisorState) -> str:
        return state["next_agent"]
    
    # 그래프 구성
    workflow = StateGraph(SupervisorState)
    
    # 노드 추가
    workflow.add_node("plan", plan_execution)
    workflow.add_node("execute", execute_step)
    workflow.add_node("synthesize", synthesize_response)
    
    # 엣지 추가
    workflow.add_edge(START, "plan")
    
    workflow.add_conditional_edges(
        "plan",
        route_next,
        {
            "execute_step": "execute",
            "synthesize_response": "synthesize",
            "end": END
        }
    )
    
    workflow.add_conditional_edges(
        "execute",
        route_next,
        {
            "execute_step": "execute",
            "synthesize_response": "synthesize",
            "end": END
        }
    )
    
    workflow.add_edge("synthesize", END)
    
    return workflow.compile()


# ============================================================
# 사용 예시
# ============================================================
async def run_supervisor(user_request: str):
    """Supervisor Agent 실행"""
    supervisor = create_reasoning_supervisor()
    
    initial_state = {
        "messages": [HumanMessage(content=user_request)],
        "original_request": "",
        "execution_plan": [],
        "current_step": 0,
        "step_results": [],
        "next_agent": "",
        "final_response": ""
    }
    
    result = await supervisor.ainvoke(initial_state)
    return result["final_response"]