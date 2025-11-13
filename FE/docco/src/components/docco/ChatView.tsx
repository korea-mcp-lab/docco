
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
  const [sseConnected, setSseConnected] = useState(false);
  const [sseMessages, setSseMessages] = useState<string[]>([]);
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

  useEffect(() => {
    // 선택된 채팅에 따라 메시지 로드
    if (selectedChatId) {
      loadChatMessages(selectedChatId);
      
      // SSE 연결 시작
      console.log('🔌 SSE 연결 시작 - 채팅방 ID:', selectedChatId);
      setSseConnected(true);
      setSseMessages([]); // 메시지 초기화
      
      const eventSource = streamChatMessages(
        Number(selectedChatId),
        (message) => {
          console.log('📨 SSE 메시지 수신:', message);
          setSseMessages(prev => [...prev, message]);
        },
        (error) => {
          console.error('❌ SSE 에러:', error);
          setSseConnected(false);
        },
        () => {
          console.log('✅ SSE 스트림 완료');
          setSseConnected(false);
        }
      );
      
      eventSourceRef.current = eventSource;
      
      // 클린업: 컴포넌트 언마운트 시 또는 채팅방 변경 시 연결 종료
      return () => {
        console.log('🔌 SSE 연결 종료');
        if (eventSourceRef.current) {
          eventSourceRef.current.close();
          eventSourceRef.current = null;
        }
        setSseConnected(false);
      };
    } else {
      // 새 채팅 시작
      setMessages([]);
      setSseMessages([]);
      setSseConnected(false);
    }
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

    try {
      // API로 메시지 전송
      const response = await sendChatMessage(Number(selectedChatId), messageContent);
      
      // 응답이 오면 메시지 목록 새로고침 (stream_url을 통해 실시간 업데이트할 수도 있음)
      await loadChatMessages(selectedChatId);
      
      console.log('메시지 전송 성공:', response);
    } catch (error) {
      console.error('메시지 전송 실패:', error);
      // 에러 발생 시 사용자에게 알림
      alert('메시지 전송에 실패했습니다. 다시 시도해주세요.');
    } finally {
      setIsLoading(false);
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
          {sseConnected && (
            <div className="flex items-center space-x-2 text-sm text-green-600">
              <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
              <span>실시간 연결됨</span>
            </div>
          )}
        </div>
      </div>

      {/* SSE 메시지 디버깅 영역 */}
      {sseMessages.length > 0 && (
        <div className="px-6 py-4 bg-blue-50 border-b border-blue-200">
          <h3 className="text-sm font-semibold text-blue-900 mb-2">
            🔍 SSE 실시간 메시지 수신 (총 {sseMessages.length}개)
          </h3>
          <div className="space-y-1 max-h-40 overflow-y-auto">
            {sseMessages.map((msg, idx) => (
              <div key={idx} className="text-xs font-mono bg-white p-2 rounded border border-blue-200">
                <span className="text-gray-500 mr-2">#{idx + 1}</span>
                {msg}
              </div>
            ))}
          </div>
        </div>
      )}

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
                      
                      <div className={`text-xs text-gray-500 mt-2 ${message.role === 'user' ? 'text-right' : ''}`}>
                        {formatTimeAgo(message.created_at)}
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
