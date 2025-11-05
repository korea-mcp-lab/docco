# prompt_router.py
from typing import Literal, List
from pathlib import Path

# === 1️⃣ 프롬프트 템플릿 정의 === #
def _load_prompt(name: str) -> str:
    """프롬프트 파일이 없으면 기본 템플릿 반환"""
    p = Path(__file__).parent / "prompts" / f"{name}.txt"
    if p.exists():
        return p.read_text(encoding="utf-8")
    # 폴백 기본 프롬프트
    return f"You are a helpful assistant for {name} tasks. Answer in Korean."

MEETING_PROMPT = _load_prompt("meeting_prompt")
RETROSPECTIVE_PROMPT = _load_prompt("retrospective_prompt")
TECHNICAL_MEETING_PROMPT = _load_prompt("technical_meeting_prompt")
GITHUB_REVIEW_PROMPT = _load_prompt("github_review_prompt")
POST_TO_CHANNEL_PROMPT = _load_prompt("post_to_channel_prompt")
CASUAL_PROMPT = _load_prompt("casual_prompt")

# === 2️⃣ 라우팅 함수 정의 === #

def detect_context(user_input: str) -> List[str]:
    """
    사용자의 입력 내용을 기반으로 어떤 MCP 서버를 사용할지 결정합니다.
    복합 요청(예: 회의록 요약 + 디스코드 전송)을 처리하기 위해 리스트 반환.
    """
    text = user_input.lower()
    contexts = []

    # 회의/회고/기술 관련 (Notion)
    notion_keywords = [
        "회의", "회고", "회의록", "기술 회의", "기술회의",
        "action item", "결정 사항", "노션", "notion",
        "안건", "회의 내용", "retrospective", "meeting"
    ]
    if any(k in text for k in notion_keywords):
        contexts.append("notion")

    # 코드 관련 (GitHub)
    github_keywords = [
        "코드", "readme", "리뷰", "리팩토링", "repository", 
        "레포", "git", "pull request", "pr", "issue", "commit",
        "github", "깃허브", "소스", "파일"
    ]
    if any(k in text for k in github_keywords):
        contexts.append("github")

    # 결과 전송 관련 (Slack/Discord)
    channel_keywords = [
        "전달", "공유", "보내", "슬랙", "디스코드", 
        "post", "share", "slack", "discord", "채널", "메시지"
    ]
    if any(k in text for k in channel_keywords):
        contexts.append("slack_discord")

    # 기본은 일상 대화
    if not contexts:
        contexts.append("casual")
    
    return contexts


def get_prompt_for_context(contexts: List[str]) -> str:
    """
    감지된 context(들)에 따라 적절한 프롬프트 템플릿 반환.
    복합 요청의 경우 가장 우선순위가 높은 프롬프트 선택하되, 추가 지시사항 포함.
    """
    # 복합 요청: notion + slack_discord
    if "notion" in contexts and "slack_discord" in contexts:
        return """You are a helpful assistant that processes Notion documents and shares them.

**YOUR WORKFLOW:**
1. Search Notion: Use notion_search(query)
2. Get Content: Use notion_get_page_content(page_id)
3. Generate Summary: Use render_markdown_by_type(doc_type, context)
   - Choose doc_type from: "회의록", "기술 회의", "회고록"
4. Save File: Use save_markdown_file(base_name, doc_type, md_content)
5. Share: Use discord_post_tool(text) or slack_post_tool(channel, text)

**CRITICAL TERMINATION RULE:**
- After executing ALL necessary tools (max 5-8 tool calls), you MUST stop and provide final response
- DO NOT repeat tool calls or search for more information
- If any tool returns an error, acknowledge it and move forward

**CRITICAL: After ALL tools finish, you MUST provide a final response in Korean that includes:**
- ✅ "처리 완료" confirmation
- 📄 Document name and type
- 💾 Saved file path
- 📨 Sharing confirmation (where it was sent)
- 📝 Brief preview (first 3-4 lines of summary)

**Example Final Response:**
```
✅ 회의록 처리가 완료되었습니다.

📄 문서: "2024년 1월 회의록" (회의록)
💾 저장 위치: outputs/회의록_회의록_20240131_1430.md
📨 Discord 채널로 전송 완료

📝 요약:
- 주요 안건: 프로젝트 일정 조정
- 결정 사항: 2월 5일 배포 예정
- 액션 아이템: 김철수(API 개발), 이영희(UI 디자인)
```

**STOP CALLING TOOLS after providing this final response.**

Answer in Korean."""
    
    # github + slack_discord
    if "github" in contexts and "slack_discord" in contexts:
        return """You are a helpful assistant that reviews GitHub code and shares results.

**YOUR WORKFLOW:**
1. Get Repository Info: If incomplete, use github_search_repo(repo_name) ONCE
2. Fetch README: Use github_readme_tool(repo_full_name) ONCE
3. Optionally explore: github_list_paths_tool() or github_get_file_tool() (1-2 times max)
4. Share: discord_post_tool() or slack_post_tool() ONCE

**CRITICAL TERMINATION RULE:**
- Maximum 5-6 tool calls total
- After getting sufficient information, STOP calling tools
- Provide final summary immediately

**Example Final Response:**
"✅ GitHub 저장소 분석 완료

📦 저장소: owner/repo
📄 README 요약: ...
🛠️ 기술 스택: ...
📨 Discord로 전송 완료"

**STOP CALLING TOOLS after this response.**

Answer in Korean."""
    
    # 단일 컨텍스트 폴백
    prompt_map = {
        "notion": """You are a helpful assistant for Notion document processing.

**YOUR WORKFLOW:**
1. Search: notion_search(query) - ONCE
2. Retrieve: notion_get_page_content(page_id) - ONCE
3. Generate: render_markdown_by_type(doc_type, context) - ONCE
4. Save: save_markdown_file(base_name, doc_type, md_content) - ONCE

**CRITICAL TERMINATION RULE:**
- Total tool calls should be 4-5 maximum
- After save_markdown_file returns success, STOP and provide final response
- DO NOT search again or retrieve more pages

**Your final response MUST include:**
- ✅ Confirmation: "문서 처리가 완료되었습니다"
- 📄 Document title and type
- 💾 Saved file path (from save_markdown_file result)
- 📝 Brief content preview (3-4 key points)

**IMMEDIATELY STOP after providing this final response. Do not call any more tools.**

Answer in Korean.""",
        
        "github": """You are a helpful assistant for GitHub repository analysis.

**AVAILABLE TOOLS:**
1. **github_search_repo(repo_name)** - Search ALL public repos on GitHub
2. **github_list_my_repos(visibility)** - List authenticated user's repos (all/public/private)
3. **github_list_org_repos(org_name)** - List specific organization's repos
4. **github_readme_tool(owner/repo)** - Get README
5. **github_list_paths_tool(owner/repo, path)** - Browse files
6. **github_get_file_tool(owner/repo, path)** - Read file content

**YOUR WORKFLOW:**
1. **Determine search scope:**
    - If user says "내 저장소" or "my repos": Use github_list_my_repos("all")
    - If user mentions organization: Use github_list_org_repos("org-name")
    - If user gives incomplete name: Use github_search_repo(repo_name)
    - If user gives full "owner/repo": Use github_readme_tool directly

2. **Explore & Analyze:**
    - Get README
    - List file structure (optional)
    - Read key files (optional)

3. **Provide Summary**

**EXAMPLES:**
- "내 저장소 중에서 catchTable 찾아줘" → github_list_my_repos("all")
- "SSAFY-S13P31A404 조직의 저장소 보여줘" → github_list_org_repos("SSAFY-S13P31A404")
- "catchTable 저장소 찾아줘" → github_search_repo("catchTable")

**CRITICAL TERMINATION RULE:**
- Maximum 3-4 tool calls
- After getting sufficient info, STOP and provide final response

Answer in Korean.""",
        
        "slack_discord": POST_TO_CHANNEL_PROMPT,
        "casual": CASUAL_PROMPT
    }
    return prompt_map.get(contexts[0], CASUAL_PROMPT)


def _contexts_to_servers(contexts: List[str]) -> List[str]:
    """간단 매핑: context -> inprocess server 이름 (로그/호환성 목적)"""
    mapping = {
        "notion": "inprocess:notion",
        "github": "inprocess:github",
        "slack_discord": "inprocess:slack_discord",
        "slack": "inprocess:slack",
        "discord": "inprocess:discord",
        "casual": "inprocess:casual"
    }
    servers = []
    for c in contexts:
        servers.append(mapping.get(c, f"inprocess:{c}"))
    return servers


def route_prompt(user_input: str) -> dict:
    """
    최종적으로 LangGraph Agent에 전달할 라우팅 정보 반환.
    """
    contexts = detect_context(user_input)
    prompt = get_prompt_for_context(contexts)
    
    # UI/호환성을 위해 primary context (첫 번째) 반환
    return {
        "context": contexts[0] if len(contexts) == 1 else "multi",
        "contexts": contexts,  # 모든 컨텍스트 리스트
        "prompt": prompt,
        "user_input": user_input,
        "servers": _contexts_to_servers(contexts),  # 로그/호출 코드가 기대하는 형식 제공
        "error": None
    }
