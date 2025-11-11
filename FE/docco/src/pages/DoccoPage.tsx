import { useState, useEffect } from 'react';
import { useLocation, useParams } from 'react-router-dom';
import Header from '../components/layout/Header';
import Sidebar from '../components/layout/Sidebar';
import DashboardOverview from '../components/docco/DashboardOverview';
import DocumentView from '../components/docco/DocumentView';
import ChatView from '../components/docco/ChatView';

export default function DoccoPage() {
  const location = useLocation();
  const { teamId } = useParams();
  const [mode, setMode] = useState<'documents' | 'chat'>('documents');
  const [selectedDocType, setSelectedDocType] = useState('all');
  const [selectedChatId, setSelectedChatId] = useState<string | null>(null);
  const [refreshChatList, setRefreshChatList] = useState(0);
  
  // URL 쿼리 파라미터 읽기
  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const typeParam = params.get('type');
    const chatParam = params.get('chat');
    
    if (chatParam !== null) {
      // chat 파라미터가 있으면 채팅 모드로 전환
      setMode('chat');
      if (chatParam) {
        // chat=1 형태로 값이 있으면 해당 채팅 선택
        setSelectedChatId(chatParam);
      } else {
        // chat 파라미터만 있고 값이 없으면 null
        setSelectedChatId(null);
      }
    } else if (typeParam) {
      // type 파라미터가 있으면 문서 모드
      setMode('documents');
      setSelectedDocType(typeParam);
    } else {
      // 아무것도 없으면 문서 모드 + all
      setMode('documents');
      setSelectedDocType('all');
    }
  }, [location.search]);

  const handleModeChange = (newMode: 'documents' | 'chat') => {
    setMode(newMode);
    if (newMode === 'documents') {
      setSelectedChatId(null);
    }
  };

  const handleDocumentTypeSelect = (type: string) => {
    setSelectedDocType(type);
  };

  const handleChatSelect = (chatId: string) => {
    setSelectedChatId(chatId);
  };

  const handleNewChatCreated = () => {
    // 새 채팅이 생성되면 사이드바 채팅 목록을 새로고침하기 위해 상태 업데이트
    setRefreshChatList(prev => prev + 1);
  };

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      <Header 
        teamId={teamId}
      />
      
      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          mode={mode}
          onModeChange={handleModeChange}
          onDocumentTypeSelect={handleDocumentTypeSelect}
          onChatSelect={handleChatSelect}
          onNewChatCreated={handleNewChatCreated}
          refreshTrigger={refreshChatList}
        />
        
        <main className="flex-1 overflow-auto">
          {mode === 'documents' ? (
            selectedDocType === 'all' ? (
              <DashboardOverview />
            ) : (
              <DocumentView documentType={selectedDocType} />
            )
          ) : (
            <ChatView 
              selectedChatId={selectedChatId}
              onNewChatCreated={handleNewChatCreated}
            />
          )}
        </main>
      </div>
    </div>
  );
}
