import { useState, useRef, useEffect } from 'react';
import Card from '../common/Card';
import Button from '../common/Button';
import { getTypeIcon, getTypeName } from '../../utils/documentUtils';
import { getChatMessages, sendChatMessage, createChatRoom, streamChatMessages, type ChatMessage } from '../../api/chats';
import { formatTimeAgo } from '../../utils/dateFormat';
import { useParams, useNavigate } from 'react-router-dom';
import NewChatModal from './NewChatModal';

interface ChatViewProps {
  selectedChatId: string | null;
  onNewChatCreated?: () => void;
}

interface Message {
  id: string;
  chat_room_id: number;
  role: 'user' | 'ai';
  content: string;
  created_at: string;
  isStreaming?: boolean;
  sources?: Array<{
    title: string;
    type: string;
    url: string;
  }>;
}

export default function ChatView({ selectedChatId, onNewChatCreated }: ChatViewProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showNewChatModal, setShowNewChatModal] = useState(false);
  const [creatingChat, setCreatingChat] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const eventSourceRef = useRef<EventSource | null>(null);
  const { teamId } = useParams();
  const navigate = useNavigate();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // SSE 연결을 시작하는 함수
  const connectSSE = (chatId: number, aiMessageId?: string) => {
    const eventSource = streamChatMessages(
      chatId,
      (message) => {
        try {
          const data = JSON.parse(message);         
          
          // content 타입 - AI 최종 응답
          if (data.type === 'content') {
            setMessages(prev => 
              prev.map(msg => 
                msg.id === aiMessageId
                  ? { ...msg, content: data.content }
                  : msg
              ));
          }
          
          // tool_call 타입 - 도구 사용 중 메시지로 대체
          else if (data.type === 'tool_call') {
            let toolInfo = '도구';
            if (data.tool_calls && Array.isArray(data.tool_calls) && data.tool_calls.length > 0) {
              const toolNames = data.tool_calls.map((tc: { name: string }) => tc.name).join(', ');
              toolInfo = toolNames;
            }
            setMessages(prev => 
              prev.map(msg => 
                msg.id === aiMessageId 
                  ? { ...msg, content: `⚙️ 도구 사용 중: ${toolInfo}...` }
                  : msg
              )
            );
          }
          
          // thinking 타입 - 생각하는 중 메시지로 대체
          else if (data.type === 'thinking') {
            setMessages(prev => 
              prev.map(msg => 
                msg.id === aiMessageId 
                  ? { ...msg, content: '💭 생각하는 중...' }
                  : msg
              )
            );
          }
          
          // tool_result 타입 - 도구 실행 완료 메시지로 대체
          else if (data.type === 'tool_result') {
            setMessages(prev => 
              prev.map(msg => 
                msg.id === aiMessageId 
                  ? { ...msg, content: '✅ 도구 실행 완료' }
                  : msg
              )
            );
          }
          
          // error 타입 - 에러 발생
          else if (data.type === 'error' && data.message) {
            setMessages(prev => 
              prev.map(msg => 
                msg.id === aiMessageId 
                  ? { ...msg, content: `❌ 오류 발생:\n${data.message}`, isStreaming: false }
                  : msg
              )
            );
            setIsLoading(false);
          }
          
          // 기타 타입 - 로그만 남김
          else {
            console.log('📋 기타 메시지:', data.type);
          }
        } catch (e) {
          console.error('메시지 파싱 실패:', e);
        }
      },
      (error) => {
        console.error('❌ SSE 에러:', error);
        if (aiMessageId) {
          setIsLoading(false);
        }
      },
      () => {
        console.log('✅ 메시지 스트림 완료 - done 수신');
        if (aiMessageId) {
          setMessages(prev => 
            prev.map(msg => 
              msg.id === aiMessageId 
                ? { ...msg, isStreaming: false }
                : msg
            )
          );
          setIsLoading(false);
        }
        
        // done 받으면 연결 종료 (재연결 안 함)
        eventSourceRef.current = null;
      }
    );
    
    eventSourceRef.current = eventSource;
  };

  useEffect(() => {
    // 선택된 채팅에 따라 메시지 로드
    if (selectedChatId) {
      loadChatMessages(selectedChatId);
    } else {
      // 새 채팅 시작
      setMessages([]);
    }
    
    // 클린업: 채팅방 나갈 때 연결 종료
    return () => {
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
    };
  }, [selectedChatId]);

  const loadChatMessages = async (chatId: string) => {
    setIsLoading(true);
    try {
      // API에서 실제 채팅 메시지 가져오기
      const chatMessages = await getChatMessages(Number(chatId));
      
      // API 응답을 Message 타입으로 변환
      const formattedMessages: Message[] = chatMessages.map((msg: ChatMessage) => ({
        id: msg.id.toString(),
        chat_room_id: msg.chat_room_id,
        role: msg.role === 'user' ? 'user' : 'ai',
        content: msg.content,
        created_at: msg.created_at,
        // sources는 AI 응답에서 파싱 가능하면 추가 (현재는 제외)
      }));
      
      setMessages(formattedMessages);
    } catch (error) {
      console.error('채팅 메시지 로드 실패:', error);
      setMessages([]);
    } finally {
      setIsLoading(false);
    }
  };


  const handleSendMessage = async () => {
    if (!inputValue.trim() || isLoading || !selectedChatId) return;

    const messageContent = inputValue;
    const userMessage: Message = {
      id: Date.now().toString(),
      chat_room_id: Number(selectedChatId),
      role: 'user',
      content: messageContent,
      created_at: new Date().toISOString()
    };

    // UI에 사용자 메시지 즉시 표시
    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    // AI 응답을 위한 빈 메시지 추가 (스트리밍으로 채워질 예정)
    const aiMessageId = `ai-${Date.now()}`;
    const aiMessage: Message = {
      id: aiMessageId,
      chat_room_id: Number(selectedChatId),
      role: 'ai',
      content: '',
      created_at: new Date().toISOString(),
      isStreaming: true
    };
    setMessages(prev => [...prev, aiMessage]);

    try {
      // 기존 연결 종료
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }

      // API로 메시지 전송
      await sendChatMessage(Number(selectedChatId), messageContent);

      connectSSE(Number(selectedChatId), aiMessageId);
    } catch (error) {
      console.error('메시지 전송 실패:', error);
      alert('메시지 전송에 실패했습니다. 다시 시도해주세요.');
      setIsLoading(false);
      // AI 메시지 제거
      setMessages(prev => prev.filter(msg => msg.id !== aiMessageId));
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  // 새 채팅 생성
  const handleCreateNewChat = async (title: string) => {
    if (!teamId) return;

    try {
      setCreatingChat(true);
      const newChat = await createChatRoom(Number(teamId), title);
      
      // 새 채팅방으로 이동
      navigate(`/docco/${teamId}?chat=${newChat.id}`);
      
      // 모달 닫기
      setShowNewChatModal(false);
      
      // 부모 컴포넌트에 알림
      onNewChatCreated?.();
    } catch (error) {
      console.error('채팅방 생성 실패:', error);
      alert('채팅방 생성에 실패했습니다. 다시 시도해주세요.');
    } finally {
      setCreatingChat(false);
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* 채팅 헤더 */}
      <div className="px-6 py-4 border-b border-gray-200 bg-white">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">AI 어시스턴트</h1>
            <p className="text-gray-600 mt-1">프로젝트에 대해 궁금한 모든 것을 질문하고 정확한 답변을 받아보세요</p>
          </div>
        </div>
      </div>

      {/* 메시지 영역 */}
      <div className="flex-1 overflow-y-auto p-6">
        {messages.length === 0 ? (
          // 채팅 없을 때 표시되는 안내문
          <div className="h-full flex items-center justify-center">
            <div className="text-center">
              <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto mb-4">
                <i className="ri-chat-3-line text-2xl text-primary"></i>
              </div>
              <h3 className="text-lg font-medium text-gray-900 mb-2">새 채팅을 만들고 AI 어시스턴트와 대화를 시작하세요</h3>
              <p className="text-gray-600 mb-6">프로젝트에 대해 궁금한 것을 질문해보세요</p>
              
              <Button onClick={() => setShowNewChatModal(true)}>
                <i className="ri-add-line mr-2"></i>
                새 채팅 시작
              </Button>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            {/* 채팅이 있을 때 */}
            {messages.map((message) => (
              <div key={message.id} className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-3xl ${message.role === 'user' ? 'order-2' : 'order-1'}`}>
                  <div className={`flex items-start space-x-3 ${message.role === 'user' ? 'flex-row-reverse space-x-reverse' : ''}`}>
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                      message.role === 'user' ? 'bg-primary' : 'bg-gray-200'
                    }`}>
                      <i className={`${message.role === 'user' ? 'ri-user-line text-white' : 'ri-robot-line text-gray-600'} text-sm`}></i>
                    </div>
                    
                    <div className={`flex-1 ${message.role === 'user' ? 'text-right' : ''}`}>
                      <div className={`inline-block p-4 rounded-lg ${
                        message.role === 'user' 
                          ? 'bg-primary text-white' 
                          : 'bg-white border border-gray-200'
                      }`}>
                        <div className="whitespace-pre-wrap">
                          {message.content}
                          {message.isStreaming && (
                            <span className="inline-block w-2 h-4 bg-gray-400 ml-1 animate-pulse"></span>
                          )}
                        </div>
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
                      
                      <div className={`text-xs text-gray-500 mt-2 ${message.role === 'user' ? 'text-right' : ''}`}>
                        {formatTimeAgo(message.created_at)}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            ))}
            

            
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* 채팅 입력창 */}
      <div className="p-6 border-t border-gray-200 bg-white">
        {!selectedChatId ? (
          // 채팅방이 선택되지 않았을 때
          <div className="flex space-x-4 opacity-50">
            <div className="flex-1">
              <textarea
                value=""
                placeholder="채팅방을 선택하거나 새 채팅을 시작하세요..."
                className="w-full px-4 py-3 border border-gray-300 rounded-lg resize-none bg-gray-50 cursor-not-allowed"
                rows={2}
                disabled
              />
            </div>
            <Button
              disabled
              className="self-end mb-2 opacity-50 cursor-not-allowed"
            >
              <i className="ri-send-plane-line"></i>
            </Button>
          </div>
        ) : (
          // 채팅방이 선택되었을 때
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
        )}
      </div>

      {/* 새 채팅 생성 모달 */}
      <NewChatModal
        isOpen={showNewChatModal}
        onClose={() => setShowNewChatModal(false)}
        onSubmit={handleCreateNewChat}
        isLoading={creatingChat}
      />
    </div>
  );
}
