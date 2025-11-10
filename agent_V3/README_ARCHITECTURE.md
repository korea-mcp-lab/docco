# Agent Architecture 설명

## create_agent vs StateGraph 직접 사용

### create_agent (사용하지 않는 이유)

```python
# LangChain의 create_react_agent 또는 create_agent
from langchain.agents import create_react_agent

agent = create_react_agent(llm, tools, prompt)
```

**제한사항:**
- 단순한 ReAct 패턴만 지원
- 도구 실행 순서 제어 어려움
- 커스텀 라우팅 로직 추가 불가
- 중간 단계 개입 어려움

### StateGraph 직접 사용 (현재 구현)

```python
from langgraph.graph import StateGraph

workflow = StateGraph(AgentState)
workflow.add_node("agent", call_agent)
workflow.add_node("tools", call_tools)
```

**장점:**

1. **세밀한 제어**
   - 각 노드의 동작을 완전히 제어
   - 조건부 라우팅 가능
   
2. **복잡한 워크플로우**
   - 도구 실행 전후 커스텀 로직
   - 병렬 실행, 순차 실행 제어
   
3. **디버깅 용이**
   - 각 단계마다 로깅
   - 상태 추적 명확
   
4. **확장성**
   - 새로운 노드 추가 쉬움
   - 멀티 에이전트 협업 구현 가능

## 현재 구현 흐름

