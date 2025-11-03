import { useState } from 'react';

interface SidebarProps {
  mode: 'documents' | 'chat';
  onModeChange: (mode: 'documents' | 'chat') => void;
  onDocumentTypeSelect?: (type: string) => void;
  onChatSelect?: (chatId: string) => void;
}

export default function Sidebar({ mode, onModeChange, onDocumentTypeSelect, onChatSelect }: SidebarProps) {
  const [selectedDocType, setSelectedDocType] = useState('all');
  
  // 문서 분류 예시 데이터
  const documentTypes = [
    { id: 'all', name: '전체 문서', icon: 'ri-file-list-3-line', count: 156 },
    { id: 'meeting', name: '회의록', icon: 'ri-team-line', count: 45 },
    { id: 'retrospective', name: '회고록', icon: 'ri-feedback-line', count: 23 },
    { id: 'technical', name: '기술문서', icon: 'ri-code-box-line', count: 88 },
    { id: 'spec', name: '스펙 문서', icon: 'ri-file-chart-line', count: 0 }
  ];

  // 채팅 예시 데이터
  const recentChats = [
    { id: '1', title: 'React 컴포넌트 구조 질문', time: '2시간 전' },
    { id: '2', title: 'API 설계 관련 문의', time: '1일 전' },
    { id: '3', title: '데이터베이스 스키마 검토', time: '2일 전' },
    { id: '4', title: '프로젝트 아키텍처 논의', time: '3일 전' },
    { id: '5', title: '성능 최적화 방안', time: '1주 전' }
  ];

  return (
    <div className="w-64 bg-white border-r border-gray-200 h-full flex flex-col">
      {/* 토글 영역 */}
      <div className="p-4 border-b border-gray-200">
        <div className="flex bg-gray-100 rounded-lg p-1">
          <button
            onClick={() => onModeChange('documents')}
            className={`flex-1 px-3 py-2 text-sm font-medium rounded-md transition-colors cursor-pointer ${
              mode === 'documents' 
                ? 'bg-white text-primary shadow-sm' 
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <i className="ri-file-text-line mr-2"></i>
            문서
          </button>
          <button
            onClick={() => onModeChange('chat')}
            className={`flex-1 px-3 py-2 text-sm font-medium rounded-md transition-colors cursor-pointer ${
              mode === 'chat' 
                ? 'bg-white text-primary shadow-sm' 
                : 'text-gray-600 hover:text-gray-900'
            }`}
          >
            <i className="ri-chat-3-line mr-2"></i>
            채팅
          </button>
        </div>
      </div>

      {/* 콘텐츠 영역(목록) */}
      <div className="flex-1 overflow-y-auto">
        {mode === 'documents' ? (
          // 문서 목록
          <div className="p-4">
            <h3 className="text-sm font-semibold text-gray-900 mb-3">문서 분류</h3>
            <nav className="space-y-1">
              {documentTypes.map((type) => (
                <button
                  key={type.id}
                  onClick={() => {
                    setSelectedDocType(type.id);
                    onDocumentTypeSelect?.(type.id);
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 text-sm rounded-lg transition-colors cursor-pointer ${
                    selectedDocType === type.id
                      ? 'bg-primary/10 text-primary'
                      : 'text-gray-700 hover:bg-gray-100'
                  }`}
                >
                  <div className="flex items-center">
                    <i className={`${type.icon} mr-3 text-base`}></i>
                    <span>{type.name}</span>
                  </div>
                  <span className="text-xs text-gray-600">
                    {type.count}
                  </span>
                </button>
              ))}
            </nav>
          </div>
        ) : (
          <div className="p-4">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-gray-900">채팅 기록</h3>
              <button className="p-1 text-gray-400 hover:text-gray-600 cursor-pointer">
                <i className="ri-add-line text-base"></i>
              </button>
            </div>
            <div className="space-y-2">
              {recentChats.map((chat) => (
                <button
                  key={chat.id}
                  onClick={() => onChatSelect?.(chat.id)}
                  className="w-full p-3 text-left rounded-lg hover:bg-gray-50 border border-transparent hover:border-gray-200 transition-colors cursor-pointer"
                >
                  <div className="text-sm font-medium text-gray-900 mb-1 line-clamp-2">
                    {chat.title}
                  </div>
                  <div className="text-xs text-gray-500">{chat.time}</div>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
