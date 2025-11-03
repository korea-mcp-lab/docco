
import { useState, useRef, useEffect } from 'react';
import Card from '../common/Card';
import Button from '../common/Button';
import { getTypeIcon, getTypeName } from '../../utils/documentUtils';

interface ChatViewProps {
  selectedChatId: string | null;
}

interface Message {
  id: string;
  type: 'user' | 'assistant';
  content: string;
  timestamp: string;
  sources?: Array<{
    title: string;
    type: string;
    url: string;
  }>;
}

export default function ChatView({ selectedChatId }: ChatViewProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    // 선택된 채팅에 따라 메시지 로드
    if (selectedChatId) {
      loadChatMessages(selectedChatId);
    } else {
      // 새 채팅 시작
      setMessages([]);
    }
  }, [selectedChatId]);

  const loadChatMessages = (chatId: string) => {
    // 시뮬레이션된 채팅 기록
    const chatHistory: Record<string, Message[]> = {
      '1': [
        {
          id: '1',
          type: 'user',
          content: 'React 컴포넌트에서 상태 관리는 어떻게 하는 것이 좋을까요?',
          timestamp: '2시간 전'
        },
        {
          id: '2',
          type: 'assistant',
          content: 'React에서 상태 관리는 컴포넌트의 복잡도와 상태의 범위에 따라 다양한 방법을 사용할 수 있습니다.\n\n1. **로컬 상태**: useState, useReducer 사용\n2. **전역 상태**: Context API, Redux, Zustand 등 사용\n3. **서버 상태**: React Query, SWR 등 사용\n\n관련 문서에서 더 자세한 내용을 확인하실 수 있습니다.',
          timestamp: '2시간 전',
          sources: [
            {
              title: 'React 상태 관리 가이드',
              type: 'technical',
              url: '/documents/react-state-management'
            },
            {
              title: 'Context API vs Redux 비교',
              type: 'technical',
              url: '/documents/context-vs-redux'
            }
          ]
        }
      ],
      '2': [
        {
          id: '3',
          type: 'user',
          content: 'API 설계할 때 RESTful 원칙을 어떻게 적용해야 하나요?',
          timestamp: '1일 전'
        },
        {
          id: '4',
          type: 'assistant',
          content: 'RESTful API 설계 시 다음 원칙들을 따르는 것이 좋습니다:\n\n1. **자원 중심 설계**: URL은 자원을 나타내야 합니다\n2. **HTTP 메서드 활용**: GET, POST, PUT, DELETE 적절히 사용\n3. **상태 없음**: 각 요청은 독립적이어야 합니다\n4. **계층화**: 클라이언트는 서버의 내부 구조를 알 필요 없음\n\n프로젝트의 API 설계 문서에서 구체적인 예시를 확인하실 수 있습니다.',
          timestamp: '1일 전',
          sources: [
            {
              title: 'API 설계 문서 v2.0',
              type: 'technical',
              url: '/documents/api-design-v2'
            }
          ]
        }
      ]
    };

    setMessages(chatHistory[chatId] || []);
  };

  const handleSendMessage = async () => {
    if (!inputValue.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      content: inputValue,
      timestamp: '방금 전'
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    // 시뮬레이션된 AI 응답
    setTimeout(() => {
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        type: 'assistant',
        content: `"${inputValue}"에 대한 답변입니다.\n\n관련 문서를 검색한 결과, 다음과 같은 정보를 찾았습니다. 프로젝트 문서에서 더 자세한 내용을 확인하실 수 있습니다.\n\n구체적인 구현 방법이나 추가 질문이 있으시면 언제든 말씀해 주세요.`,
        timestamp: '방금 전',
        sources: [
          {
            title: '관련 기술 문서',
            type: 'technical',
            url: '/documents/related-tech-doc'
          },
          {
            title: '프로젝트 회의록',
            type: 'meeting',
            url: '/documents/project-meeting'
          }
        ]
      };

      setMessages(prev => [...prev, assistantMessage]);
      setIsLoading(false);
    }, 2000);
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* 채팅 헤더 */}
      <div className="px-6 py-4 border-b border-gray-200 bg-white">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">AI 문서 어시스턴트</h1>
            <p className="text-gray-600 mt-1">문서에 대해 질문하고 정확한 답변을 받아보세요</p>
          </div>
          <Button variant="outline">
            <i className="ri-add-line mr-2"></i>
            새 채팅
          </Button>
        </div>
      </div>

      {/* 메시지 영역 */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.length === 0 ? (
          // 채팅 없을 때 표시되는 안내문
          <div className="text-center py-6">
            <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
              <i className="ri-chat-3-line text-2xl text-primary"></i>
            </div>
            <h3 className="text-lg font-medium text-gray-900 mb-2">AI 어시스턴트와 대화를 시작하세요</h3>
            <p className="text-gray-600 mb-6">프로젝트 문서에 대해 궁금한 것을 질문해보세요</p>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-2xl mx-auto">
              <Card hover className="p-4">
                <div className="flex items-center space-x-3">
                  <i className="ri-lightbulb-line text-blue-600"></i>
                  <span className="text-sm text-gray-700">React 컴포넌트 최적화 방법은?</span>
                </div>
              </Card>
              
              <Card hover className="p-4">
                <div className="flex items-center space-x-3">
                  <i className="ri-code-box-line text-green-600"></i>
                  <span className="text-sm text-gray-700">API 설계 가이드라인을 알려주세요</span>
                </div>
              </Card>
              
              <Card hover className="p-4">
                <div className="flex items-center space-x-3">
                  <i className="ri-team-line text-purple-600"></i>
                  <span className="text-sm text-gray-700">최근 회의에서 논의된 내용은?</span>
                </div>
              </Card>
              
              <Card hover className="p-4">
                <div className="flex items-center space-x-3">
                  <i className="ri-feedback-line text-orange-600"></i>
                  <span className="text-sm text-gray-700">프로젝트 회고록에서 개선사항은?</span>
                </div>
              </Card>
            </div>
          </div>
        ) : (
          <>
            {/* 채팅이 있을 때 */}
            {messages.map((message) => (
              <div key={message.id} className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-3xl ${message.type === 'user' ? 'order-2' : 'order-1'}`}>
                  <div className={`flex items-start space-x-3 ${message.type === 'user' ? 'flex-row-reverse space-x-reverse' : ''}`}>
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                      message.type === 'user' ? 'bg-primary' : 'bg-gray-200'
                    }`}>
                      <i className={`${message.type === 'user' ? 'ri-user-line text-white' : 'ri-robot-line text-gray-600'} text-sm`}></i>
                    </div>
                    
                    <div className={`flex-1 ${message.type === 'user' ? 'text-right' : ''}`}>
                      <div className={`inline-block p-4 rounded-lg ${
                        message.type === 'user' 
                          ? 'bg-primary text-white' 
                          : 'bg-white border border-gray-200'
                      }`}>
                        <div className="whitespace-pre-wrap">{message.content}</div>
                      </div>
                      
                      {message.sources && message.sources.length > 0 && (
                        <div className="mt-3 space-y-2">
                          <p className="text-sm text-gray-600 font-medium">참고 문서:</p>
                          {message.sources.map((source, index) => (
                            <Card key={index} className="p-3 hover:bg-gray-50 cursor-pointer">
                              <div className="flex items-center space-x-3">
                                <i className={`${getTypeIcon(source.type)} text-gray-600`}></i>
                                <div className="flex-1">
                                  <h4 className="text-sm font-medium text-gray-900">{source.title}</h4>
                                  <p className="text-xs text-gray-500">{getTypeName(source.type)}</p>
                                </div>
                                <i className="ri-external-link-line text-gray-400"></i>
                              </div>
                            </Card>
                          ))}
                        </div>
                      )}
                      
                      <div className={`text-xs text-gray-500 mt-2 ${message.type === 'user' ? 'text-right' : ''}`}>
                        {message.timestamp}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
            
            {isLoading && (
              <div className="flex justify-start">
                <div className="max-w-3xl">
                  <div className="flex items-start space-x-3">
                    <div className="w-8 h-8 bg-gray-200 rounded-full flex items-center justify-center">
                      <i className="ri-robot-line text-gray-600 text-sm"></i>
                    </div>
                    <div className="bg-white border border-gray-200 rounded-lg p-4">
                      <div className="flex items-center space-x-2">
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
                        <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </>
        )}
      </div>

      {/* 채팅 입력창 */}
      <div className="p-6 border-t border-gray-200 bg-white">
        <div className="flex space-x-4">
          <div className="flex-1">
            <textarea
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="문서에 대해 질문해보세요..."
              className="w-full px-4 py-3 border border-gray-300 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-transparent"
              rows={2}
              disabled={isLoading}
            />
          </div>
          <Button
            onClick={handleSendMessage}
            disabled={!inputValue.trim() || isLoading}
            className="self-end mb-2"
          >
            <i className="ri-send-plane-line"></i>
          </Button>
        </div>
        
        {/* <div className="flex items-center justify-between mt-3 text-sm text-gray-500">
          <span>Enter로 전송, Shift+Enter로 줄바꿈</span>
          <span>{inputValue.length}/2000</span>
        </div> */}
      </div>
    </div>
  );
}
