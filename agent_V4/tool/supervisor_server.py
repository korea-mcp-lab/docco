"""
Supervisor Server - 모든 도구를 통합 관리하는 LangChain 기반 에이전트 서버
"""
import os
import sys
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.callbacks import BaseCallbackHandler

# 현재 디렉토리를 Python 경로에 추가
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from supervisor_tools import get_all_tools

load_dotenv()

class StreamlitCallbackHandler(BaseCallbackHandler):
    """Streamlit에서 안전하게 사용할 수 있는 커스텀 콜백 핸들러"""
    
    def on_tool_start(self, serialized, input_str, **kwargs):
        """도구 실행 시작"""
        pass
    
    def on_tool_end(self, output, **kwargs):
        """도구 실행 완료"""
        pass
    
    def on_tool_error(self, error, **kwargs):
        """도구 실행 오류"""
        pass

class SupervisorAgent:
    """모든 도구를 관리하고 사용자 요청을 처리하는 Supervisor Agent"""
    
    def __init__(self, model_name: str = "gpt-4o-mini", temperature: float = 0, verbose: bool = False):
        """
        Args:
            model_name: 사용할 OpenAI 모델 이름
            temperature: 모델의 창의성 수준 (0~1)
            verbose: 디버그 모드 활성화 (기본값: False)
        """
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY 환경 변수가 설정되어 있지 않습니다.")
        
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=temperature,
            api_key=api_key
        )
        
        # 모든 도구 로드
        self.tools = get_all_tools()
        
        # LLM에 도구 바인딩
        self.llm_with_tools = self.llm.bind_tools(self.tools)
        
        # 프롬프트 설정
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", self._get_system_prompt()),
            ("human", "{input}"),
        ])
        
        self.verbose = verbose
    
    def _get_system_prompt(self) -> str:
        """시스템 프롬프트 반환"""
        return """당신은 여러 플랫폼(Discord, Notion, GitHub, Jira, Slack, Mattermost)을 관리하는 AI Supervisor입니다.

**주요 역할:**
1. 사용자의 요청을 분석하고 적절한 도구를 선택합니다
2. 필요한 경우 여러 도구를 순차적으로 실행하여 복잡한 작업을 수행합니다
3. 작업 결과를 명확하고 이해하기 쉽게 요약합니다

**사용 가능한 도구:**
- Discord: 메시지 전송, 메시지 조회
- Notion: 페이지 검색, 생성, 수정
- GitHub: 이슈/PR 생성, 조회
- Jira: 이슈 관리
- Slack: 메시지 전송, 채널 목록, 메시지 조회
- Mattermost: 메시지 전송, 채널 관리

**작업 방식:**
1. 사용자 요청을 분석하세요
2. 필요한 도구를 선택하고 실행하세요
3. 여러 단계가 필요한 경우 순차적으로 실행하세요
4. 결과를 명확하게 요약하세요

**중요 원칙:**
- 사용자에게 명확한 피드백을 제공하세요
- 오류 발생 시 원인과 해결 방법을 설명하세요
- 민감한 정보(토큰, 비밀번호)는 절대 노출하지 마세요
"""
    
    def run(self, user_input: str) -> str:
        """
        사용자 입력을 처리하고 결과를 반환합니다.
        
        Args:
            user_input: 사용자의 요청
            
        Returns:
            처리 결과
        """
        try:
            # 프롬프트 포맷팅
            messages = self.prompt.format_messages(input=user_input)
            response = self.llm_with_tools.invoke(messages)
            
            # Tool 호출이 있는 경우
            if hasattr(response, 'tool_calls') and response.tool_calls:
                results = []
                
                for tool_call in response.tool_calls:
                    tool_name = tool_call['name']
                    tool_args = tool_call['args']
                    
                    if self.verbose:
                        print(f"🔧 도구 실행: {tool_name}")
                        print(f"📋 파라미터: {tool_args}")
                    
                    # 도구 실행
                    tool_found = False
                    for tool in self.tools:
                        if tool.name == tool_name:
                            tool_found = True
                            try:
                                result = tool.invoke(tool_args)
                                results.append(f"**{tool_name}**:\n{result}")
                                
                                if self.verbose:
                                    print(f"✅ 결과: {str(result)[:100]}...")
                            except Exception as e:
                                error_msg = f"오류: {str(e)}"
                                results.append(f"**{tool_name}** {error_msg}")
                                
                                if self.verbose:
                                    print(f"❌ 오류: {e}")
                            break
                    
                    if not tool_found:
                        results.append(f"❌ '{tool_name}' 도구를 찾을 수 없습니다.")
                
                if results:
                    return "\n\n".join(results)
                else:
                    return response.content or "작업을 완료했지만 결과가 없습니다."
            else:
                # Tool 호출이 없는 경우 직접 응답
                return response.content or "응답을 생성할 수 없습니다."
                
        except Exception as e:
            error_message = str(e)
            # 더 자세한 에러 정보 제공
            if "rate limit" in error_message.lower():
                return "❌ OpenAI API 사용량 한도에 도달했습니다. 잠시 후 다시 시도해주세요."
            elif "api key" in error_message.lower():
                return "❌ OpenAI API 키가 유효하지 않습니다. .env 파일의 OPENAI_API_KEY를 확인해주세요."
            else:
                return f"❌ 오류 발생: {error_message}"
    
    async def arun(self, user_input: str) -> str:
        """
        비동기로 사용자 입력을 처리합니다.
        
        Args:
            user_input: 사용자의 요청
            
        Returns:
            처리 결과
        """
        try:
            messages = self.prompt.format_messages(input=user_input)
            response = await self.llm_with_tools.ainvoke(messages)
            
            # Tool 호출이 있는 경우
            if hasattr(response, 'tool_calls') and response.tool_calls:
                results = []
                
                for tool_call in response.tool_calls:
                    tool_name = tool_call['name']
                    tool_args = tool_call['args']
                    
                    # 도구 실행
                    for tool in self.tools:
                        if tool.name == tool_name:
                            try:
                                result = await tool.ainvoke(tool_args)
                                results.append(f"**{tool_name}**:\n{result}")
                            except Exception as e:
                                results.append(f"**{tool_name}** 오류: {str(e)}")
                            break
                
                if results:
                    return "\n\n".join(results)
                else:
                    return response.content or "작업을 완료했지만 결과가 없습니다."
            else:
                return response.content or "응답을 생성할 수 없습니다."
                
        except Exception as e:
            return f"❌ 오류 발생: {str(e)}"

def main():
    """대화형 모드로 Supervisor Agent 실행"""
    print("🤖 Supervisor Agent 시작됨")
    print("=" * 60)
    print("모든 플랫폼 도구를 통합 관리합니다.")
    print("종료하려면 'exit', 'quit', 또는 'q'를 입력하세요.")
    print("=" * 60)
    print()
    
    agent = SupervisorAgent(verbose=True)
    
    while True:
        try:
            user_input = input("\n💬 You: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Supervisor Agent를 종료합니다.")
                break
            
            if not user_input:
                continue
            
            print("\n🤔 처리 중...\n")
            response = agent.run(user_input)
            print(f"\n🤖 Agent: {response}")
            
        except KeyboardInterrupt:
            print("\n\n👋 Supervisor Agent를 종료합니다.")
            break
        except Exception as e:
            print(f"\n❌ 오류 발생: {str(e)}")

if __name__ == "__main__":
    main()