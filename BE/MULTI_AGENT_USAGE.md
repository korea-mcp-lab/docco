# Multi-Agent System 사용 가이드

## 개요

BE의 `graph.py`에 agent_V4의 Multi-Agent Supervisor 시스템을 통합했습니다.
기존 Single-Agent 모드와 새로운 Multi-Agent 모드를 모두 지원합니다.

## 주요 변경사항

### 1. 파일 구조

```
BE/app/core/
├── graph.py                        # SuperVisor 클래스 (Single + Multi-Agent)
└── agents/
    ├── multi_agent_tools.py       # 각 에이전트별 도구 및 설정 정의
    ├── rag_agent.py               # 기존 RAG 에이전트
    ├── sync_agent.py              # 기존 Sync 에이전트
    ├── chitchat_agent.py          # 기존 Chitchat 에이전트
    └── supervisor_agent.py        # (기존 파일, 사용하지 않음)
```

### 2. Multi-Agent 구성

총 6개의 전문 에이전트:

1. **CommonAgent** (gpt-4o-mini)
   - 역할: 일상 대화, 인사말 처리
   - 도구: 없음 (순수 LLM 대화)

2. **FetchAgent** (gpt-4o)
   - 역할: 데이터 조회 (Pinecone RAG 검색)
   - 도구: `rag_agent_tool`
   - 키워드: "조회", "검색", "찾아", "문서"

3. **SyncAgent** (gpt-4o)
   - 역할: Notion 동기화 (MySQL + Pinecone)
   - 도구: `sync_notion_to_database`
   - 키워드: "동기화", "sync", "업데이트"

4. **AnalyzeAgent** (gpt-4o)
   - 역할: 데이터 분석 및 요약
   - 도구: 없음 (순수 LLM 분석)
   - 키워드: "요약", "정리", "분석"

5. **SendAgent** (gpt-4o-mini)
   - 역할: 메시지 전송 (Slack, Discord, Mattermost)
   - 도구: (향후 추가 예정)
   - 키워드: "전송", "보내", "알려"

6. **CreateAgent** (gpt-4o)
   - 역할: 리소스 생성 (Jira 티켓, GitHub 이슈)
   - 도구: (향후 추가 예정)
   - 키워드: "생성", "만들", "티켓", "이슈"

### 3. Supervisor 라우팅 로직

Supervisor는 사용자 요청을 분석하여 작업 시퀀스를 결정합니다:

**복잡한 작업 시퀀스 예시:**
```
사용자: "최근 회의록 조회해서 요약해줘"
→ Supervisor가 분석
→ 시퀀스: [FetchAgent, AnalyzeAgent]
→ FetchAgent 실행 (RAG 검색)
→ AnalyzeAgent 실행 (결과 요약)
→ FINISH
```

**동기화 + 조회 + 분석 시퀀스:**
```
사용자: "노션 동기화하고 최근 문서 분석해줘"
→ 시퀀스: [SyncAgent, FetchAgent, AnalyzeAgent]
→ 각 에이전트 순차 실행
→ FINISH
```

## API 사용 방법

### 1. Single-Agent 모드 (기존 방식)

**채팅 메시지 전송:**
```bash
POST /api/v1/chats/post/{chat_room_id}/messages
```

**쿼리 파라미터:**
- `use_multi_agent`: false (기본값)

**요청 예시:**
```bash
curl -X POST "http://localhost:8000/api/v1/chats/post/123/messages" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "안녕하세요"}'
```

### 2. Multi-Agent 모드 (신규)

**채팅 메시지 전송:**
```bash
POST /api/v1/chats/post/{chat_room_id}/messages?use_multi_agent=true
```

**쿼리 파라미터:**
- `use_multi_agent`: true

**요청 예시:**
```bash
curl -X POST "http://localhost:8000/api/v1/chats/post/123/messages?use_multi_agent=true" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"content": "최근 회의록 조회해서 요약해줘"}'
```

### 3. SSE 스트리밍

**연결:**
```bash
GET /api/v1/stream/{chat_room_id}/messages?use_multi_agent=true
```

**JavaScript 예시:**
```javascript
const eventSource = new EventSource(
  `http://localhost:8000/api/v1/stream/123/messages?use_multi_agent=true`,
  {
    headers: {
      'Authorization': 'Bearer YOUR_TOKEN'
    }
  }
);

eventSource.onmessage = (event) => {
  const data = JSON.parse(event.data);
  
  switch (data.type) {
    case 'thinking':
      console.log('AI가 생각 중...');
      break;
    case 'content':
      console.log('응답:', data.content);
      break;
    case 'tool_call':
      console.log('도구 호출:', data.tool_calls);
      break;
    case 'tool_result':
      console.log('도구 결과:', data.content);
      break;
    case 'done':
      console.log('완료');
      eventSource.close();
      break;
  }
};
```

## Multi-Agent 동작 원리

### 1. 사용자 요청 → Supervisor

```
사용자: "최근 문서 조회해줘"
  ↓
Supervisor가 키워드 분석
  ↓
"조회", "문서" 키워드 감지
  ↓
필수 시퀀스: [FetchAgent]
```

### 2. Supervisor → FetchAgent

```
Supervisor: "다음 에이전트: FetchAgent"
  ↓
FetchAgent 활성화
  ↓
rag_agent_tool 호출
  ↓
Pinecone에서 문서 검색
  ↓
결과를 task_result에 저장
```

### 3. FetchAgent → Supervisor

```
FetchAgent: 작업 완료
  ↓
Supervisor로 복귀
  ↓
시퀀스 완료 확인
  ↓
"FINISH" 결정
```

### 4. 종료

```
Supervisor: "FINISH"
  ↓
MultiAgentState 종료
  ↓
최종 응답 반환
```

## 환경 변수 설정 (config 기반)

Multi-Agent 시스템은 `getEnv()`를 사용하지 않고 `config.configurable`에서 설정을 받습니다.

**필수 설정 (BE/.env.{ENV}):**
```env
# OpenAI (필수)
OPENAI_API_KEY=sk-...
OPENAI_API_BASE=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o

# Pinecone (RAG용, 필수)
PINECONE_API_KEY=...
PINECONE_INDEX_NAME=...

# Notion (Sync용)
NOTION_API_KEY=...

# Slack (Send용, 향후)
SLACK_BOT_TOKEN=...

# Jira (Create용, 향후)
JIRA_SERVER=...
JIRA_EMAIL=...
JIRA_API_TOKEN=...
```

**API 토큰은 DB에서 관리:**
- `crud_token.get_tokens_by_team()`으로 팀별 토큰 조회
- `config.api_tokens`로 각 에이전트에 전달
- 현재 지원: Notion, Mattermost

## 로그 확인

Multi-Agent 실행 시 로그를 통해 진행 상황을 확인할 수 있습니다:

```
[Multi-Agent] 그래프 생성 시작
[CommonAgent] 생성 완료 - 모델: gpt-4o-mini, 도구 없음
[FetchAgent] 생성 완료 - 모델: gpt-4o, 도구: 1개
[SyncAgent] 생성 완료 - 모델: gpt-4o, 도구: 1개
Multi-Agent Supervisor 그래프 생성 완료

================================================================================
[Supervisor] 라우팅 결정 중...
[Supervisor] 원본 요청: 최근 문서 조회해줘...
[Supervisor] 필수 실행 시퀀스: ['FetchAgent']
[Supervisor] 최종 선택: FetchAgent

================================================================================
[FetchAgent] 작업 시작
[FetchAgent] 모델: gpt-4o
[FetchAgent] 사용 가능한 도구: 1개
[FetchAgent] 도구 호출 (1개): ['rag_agent_tool']
[FetchAgent] Tool 실행 완료, 결과 메시지 수: 1
[FetchAgent] 작업 완료

[Router] 다음 에이전트로 이동: FetchAgent

================================================================================
[Supervisor] 라우팅 결정 중...
[Supervisor] ✅ 모든 필수 작업 완료 → FINISH
[Router] 작업 완료 → 종료
[Multi-Agent] 작업 완료 (마지막 노드: supervisor)
```

## 테스트 시나리오

### 1. 일상 대화 (CommonAgent)
```
요청: "안녕하세요"
예상 결과: CommonAgent가 친근하게 응답
```

### 2. 문서 조회 (FetchAgent)
```
요청: "최근 회의록 조회해줘"
예상 결과: rag_agent_tool로 Pinecone 검색 → 문서 반환
```

### 3. 동기화 (SyncAgent)
```
요청: "노션 동기화해줘"
예상 결과: sync_notion_to_database 실행 → MySQL + Pinecone 업데이트
```

### 4. 복합 작업 (Multi-Agent)
```
요청: "노션 동기화하고 최근 문서 요약해줘"
예상 결과:
1. SyncAgent: 동기화 실행
2. FetchAgent: 문서 조회
3. AnalyzeAgent: 결과 요약
4. 최종 응답 반환
```

## 주의사항

1. **Multi-Agent 모드는 선택적**
   - 기본값은 Single-Agent (기존 방식)
   - `use_multi_agent=true`로 명시적 활성화 필요

2. **각 에이전트는 최대 2회 실행**
   - 무한 루프 방지
   - 최대 10회 반복 제한

3. **현재 미구현 에이전트**
   - SendAgent: 메시지 전송 도구 추가 필요
   - CreateAgent: Jira/GitHub 도구 추가 필요

4. **API 토큰 관리**
   - 팀별로 DB에 토큰 저장
   - `config.api_tokens`로 전달
   - 환경변수는 폴백용

## 향후 개선 사항

1. **도구 추가**
   - SendAgent: Slack, Discord, Mattermost 전송 도구
   - CreateAgent: Jira, GitHub 생성 도구

2. **SSE 이벤트 상세화**
   - `tool_progress` 이벤트 추가 (에이전트별 진행 상황)
   - Supervisor 라우팅 결정 이벤트

3. **에이전트 간 협업 강화**
   - task_result를 통한 데이터 전달 개선
   - 더 복잡한 워크플로우 지원

4. **성능 최적화**
   - 에이전트 그래프 캐싱
   - 병렬 실행 지원 (독립적인 작업)

## 문제 해결

### 문제: "Multi-Agent 모드가 작동하지 않아요"
```bash
# 로그 확인
tail -f logs/app.log | grep "Multi-Agent"

# use_multi_agent 플래그 확인
POST /api/v1/chats/post/123/messages?use_multi_agent=true
```

### 문제: "에이전트가 무한 루프에 빠졌어요"
```
로그에서 확인:
[Supervisor] ⚠️ 최대 반복 횟수(10) 도달 → 강제 FINISH
또는
[Supervisor] ⚠️ {Agent} 최대 실행 횟수(2) 초과
```

### 문제: "도구 실행 결과가 없어요"
```bash
# 로그에서 도구 실행 확인
grep "Tool 실행 완료" logs/app.log

# API 토큰 확인
SELECT * FROM tokens WHERE team_id = YOUR_TEAM_ID;
```

## 참고

- **Single-Agent 모드**: 기존 `create_react_agent` 방식, 하나의 LLM이 모든 도구 사용
- **Multi-Agent 모드**: 전문 에이전트들이 협업, Supervisor가 라우팅 제어
- **Stream Mode**: `updates` 사용 (노드별 출력 캡처)
- **State 관리**: `MultiAgentState`로 에이전트 간 데이터 전달
