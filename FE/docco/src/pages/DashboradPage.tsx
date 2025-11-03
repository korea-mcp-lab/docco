import { useState } from 'react';
import Header from '../components/layout/Header';
import Sidebar from '../components/layout/Sidebar';
import DashboardOverview from '../components/dashboard/DashboardOverview';
import DocumentView from '../components/dashboard/DocumentView';
import ChatView from '../components/dashboard/ChatView';

export default function Dashboard() {
  const [mode, setMode] = useState<'documents' | 'chat'>('documents');
  const [selectedDocType, setSelectedDocType] = useState('all');
  const [selectedChatId, setSelectedChatId] = useState<string | null>(null);
  
  const user = {
    name: '김개발',
    avatar: ''
  };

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

  const handleProfileClick = () => {
    // 마이페이지로 이동 로직
    console.log('마이페이지로 이동');
  };

  const handleLogout = () => {
    // 로그아웃 로직
    console.log('로그아웃');
  };

  return (
    <div className="h-screen flex flex-col bg-gray-50">
      <Header 
        user={user}
        onProfileClick={handleProfileClick}
        onLogout={handleLogout}
      />
      
      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          mode={mode}
          onModeChange={handleModeChange}
          onDocumentTypeSelect={handleDocumentTypeSelect}
          onChatSelect={handleChatSelect}
        />
        
        <main className="flex-1 overflow-auto">
          {mode === 'documents' ? (
            selectedDocType === 'all' ? (
              <DashboardOverview />
            ) : (
              <DocumentView documentType={selectedDocType} />
            )
          ) : (
            <ChatView selectedChatId={selectedChatId} />
          )}
        </main>
      </div>
    </div>
  );
}
