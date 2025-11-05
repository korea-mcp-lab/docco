import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import Button from '../components/common/Button';
import DocumentFullscreenModal from '../components/document/DocumentFullscreenModal';
import MarkdownRenderer from '../components/document/MarkdownRenderer';
import { getTypeIcon, getTypeName } from '../utils/documentUtils';

export default function DocumentDetailPage() {
  const navigate = useNavigate();
  const { teamId, documentType, documentId } = useParams();
  const [activeTab, setActiveTab] = useState('content');
  const [isFullscreen, setIsFullscreen] = useState(false);

  const user = {
    name: '김개발',
    avatar: ''
  };

  // 문서 상세 데이터 (예시)
  const document = {
    id: documentId,
    type: 'technical',
    title: 'React 18 새로운 기능 및 마이그레이션 가이드',
    description: 'React 18의 주요 새 기능과 마이그레이션 방법에 대한 종합적인 가이드입니다. Concurrent Features, Automatic Batching, Suspense 개선사항 등을 다룹니다.',
    author: '김개발',
    createdAt: '2024-01-15',
    updatedAt: '2024-01-20',
    tags: ['React', 'Frontend', 'Migration', 'Performance'],
    sourceDocuments: [
      { 
        id: 1,
        title: 'React 18 공식 문서', 
        url: 'https://react.dev/blog/2022/03/29/react-v18',
        type: 'external'
      },
      { 
        id: 2,
        title: 'React 18 업그레이드 가이드', 
        url: 'https://react.dev/blog/2022/03/08/react-18-upgrade-guide',
        type: 'external'
      },
    ],
    content: `# React 18 주요 변경사항

## 개요

React 18은 많은 새로운 기능과 개선사항을 포함하고 있습니다. 이 문서에서는 주요 변경사항과 마이그레이션 방법에 대해 설명합니다.

## 주요 새 기능

### 1. Concurrent Features

React 18은 concurrent rendering을 지원합니다. 이를 통해 더 나은 사용자 경험을 제공할 수 있습니다.

- **startTransition**: 긴급하지 않은 업데이트를 표시
- **useDeferredValue**: 값의 업데이트를 지연

### 2. Automatic Batching

React 18에서는 모든 업데이트가 자동으로 배치됩니다.

\`\`\`javascript
// React 17에서는 Promise, setTimeout 등에서 배치가 되지 않았지만
// React 18에서는 자동으로 배치됩니다
setTimeout(() => {
  setCount(c => c + 1);
  setFlag(f => !f);
  // React 18에서는 한 번만 렌더링됩니다
}, 1000);
\`\`\`

### 3. Suspense 개선

Suspense가 서버 사이드에서도 작동하며, 더 많은 시나리오를 지원합니다.

## 마이그레이션 가이드

### 단계 1: 종속성 업데이트

\`\`\`bash
npm install react@18 react-dom@18
\`\`\`

### 단계 2: Root API 업데이트

\`\`\`javascript
// 이전 방식
import ReactDOM from 'react-dom';
ReactDOM.render(<App />, document.getElementById('root'));

// 새로운 방식
import { createRoot } from 'react-dom/client';
const root = createRoot(document.getElementById('root'));
root.render(<App />);
\`\`\`

### 단계 3: TypeScript 타입 업데이트

React 18에서는 일부 타입이 변경되었습니다. 특히 children prop 관련 타입을 확인해야 합니다.

## 성능 최적화

React 18의 새로운 기능을 활용하면 다음과 같은 성능 향상을 기대할 수 있습니다:

- 더 빠른 초기 렌더링
- 부드러운 사용자 인터랙션
- 효율적인 리소스 관리

## 참고 자료

- [React 18 공식 문서](https://react.dev/blog/2022/03/29/react-v18)
- [Migration Guide](https://react.dev/blog/2022/03/08/react-18-upgrade-guide)
`
  };

  const tabs = [
    { id: 'content', name: '내용', icon: 'ri-file-text-line' },
    // { id: 'history', name: '버전 기록', icon: 'ri-history-line' }
  ];

//   const handleShare = () => {
//     alert('공유 기능');
//   };

//   const handleBookmark = () => {
//     alert('북마크 기능');
//   };

  const handleEdit = () => {
    alert('편집 기능');
  };

//   const handleDownload = () => {
//     alert('다운로드 기능');
//   };

//   const handlePrint = () => {
//     window.print();
//   };

  return (
    <div className="min-h-screen bg-gray-50">
      <Header 
        user={user}
        onProfileClick={() => navigate('/profile')}
        onLogout={() => navigate('/')}
      />

      <div className="max-w-6xl mx-auto p-6">
        {/* 상단 헤더 영역 */}
        <div className="mb-6">
          <div className="flex items-center justify-between mb-4">
            <button
              onClick={() => navigate(`/docco/${teamId}?type=${documentType}`)}
              className="flex items-center text-gray-600 hover:text-gray-900 cursor-pointer"
            >
              <i className="ri-arrow-left-line mr-2"></i>
              목록으로 돌아가기
            </button>
            
            <div className="flex items-center space-x-2">
              {/* <Button variant="ghost" size="sm" onClick={handleShare}>
                <i className="ri-share-line mr-2"></i>
                공유
              </Button>
              <Button variant="ghost" size="sm" onClick={handleBookmark}>
                <i className="ri-bookmark-line mr-2"></i>
                북마크
              </Button> */}
              <Button size="sm" onClick={handleEdit}>
                <i className="ri-edit-line mr-2"></i>
                편집
              </Button>
            </div>
          </div>

          {/* 문서 타이틀 영역 */}
          <Card>
            <div className="flex items-start space-x-4">
              <div className="w-12 h-12 bg-orange-100 rounded-lg flex items-center justify-center flex-shrink-0">
                <i className={`${getTypeIcon(document.type)} text-orange-600 text-2xl`}></i>
              </div>
              <div className="flex-1">
                <div className="flex items-center space-x-2 mb-2">
                  <span className="px-2 py-1 text-xs font-medium bg-orange-100 text-orange-700 rounded">
                    {getTypeName(document.type)}
                  </span>
                  {document.tags.map((tag, index) => (
                    <span key={index} className="px-2 py-1 text-xs font-medium bg-gray-100 text-gray-700 rounded">
                      #{tag}
                    </span>
                  ))}
                </div>
                <h1 className="text-2xl font-bold text-gray-900 mb-2">{document.title}</h1>
                <p className="text-gray-600 mb-4">{document.description}</p>
                
                <div className="flex items-center space-x-6 text-sm text-gray-500">
                  <div className="flex items-center">
                    <i className="ri-user-line mr-1"></i>
                    <span>{document.author}</span>
                  </div>
                  <div className="flex items-center">
                    <i className="ri-calendar-line mr-1"></i>
                    <span>작성일: {document.createdAt}</span>
                  </div>
                  <div className="flex items-center">
                    <i className="ri-time-line mr-1"></i>
                    <span>수정일: {document.updatedAt}</span>
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </div>

        {/* 원본 문서 영역 */}
        {document.sourceDocuments && document.sourceDocuments.length > 0 && (
          <Card className="mb-6">
            <h3 className="text-md font-semibold text-gray-900 mb-4">원본 문서</h3>
            <p className="text-xs text-gray-600 mb-4">이 문서는 다음 원본 문서를 바탕으로 작성되었습니다.</p>
            <div className="space-y-2">
              {document.sourceDocuments.map((source) => (
                <a
                  key={source.id}
                  href={source.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer group"
                >
                  <div className="flex items-center space-x-3">
                    <div className="w-10 h-10 bg-blue-100 rounded flex items-center justify-center">
                      <i className="ri-link text-blue-600"></i>
                    </div>
                    <div>
                      <p className="text-sm font-medium text-gray-900 group-hover:text-primary">{source.title}</p>
                      <p className="text-xs text-gray-500 truncate max-w-md">{source.url}</p>
                    </div>
                  </div>
                  <i className="ri-external-link-line text-gray-400 group-hover:text-primary"></i>
                </a>
              ))}
            </div>
          </Card>
        )}

        {/* 탭 영역 */}
        <Card className="mb-6">
          <div className="border-b border-gray-200">
            <nav className="flex space-x-8">
              {tabs.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center py-4 px-1 border-b-2 font-medium text-md cursor-pointer ${
                    activeTab === tab.id
                      ? 'border-primary text-primary'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  <i className={`${tab.icon} mr-2`}></i>
                  {tab.name}
                </button>
              ))}
            </nav>
          </div>

          {/* 탭 컨텐츠 */}
          <div className="py-6">
            {activeTab === 'content' && (
              <div>
                <div className="flex justify-end space-x-2 mb-4">
                  {/* <Button variant="ghost" size="sm" onClick={handlePrint}>
                    <i className="ri-printer-line mr-2"></i>
                    인쇄
                  </Button>
                  <Button variant="ghost" size="sm" onClick={handleDownload}>
                    <i className="ri-download-line mr-2"></i>
                    다운로드
                  </Button> */}
                  <Button variant="ghost" size="sm" onClick={() => setIsFullscreen(true)}>
                    <i className="ri-fullscreen-line mr-2"></i>
                    전체화면
                  </Button>
                </div>
                
                <MarkdownRenderer content={document.content} />
              </div>
            )}

            {activeTab === 'history' && (
              <div className="space-y-4">
                <div className="flex items-start space-x-4 p-4 bg-gray-50 rounded-lg">
                  <div className="w-2 h-2 bg-primary rounded-full mt-2"></div>
                  <div className="flex-1">
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-semibold text-gray-900">최신 버전</span>
                      <span className="text-sm text-gray-500">2024-01-20 14:30</span>
                    </div>
                    <p className="text-sm text-gray-600">김개발님이 문서를 수정했습니다.</p>
                  </div>
                </div>
                
                <div className="flex items-start space-x-4 p-4 bg-gray-50 rounded-lg">
                  <div className="w-2 h-2 bg-gray-300 rounded-full mt-2"></div>
                  <div className="flex-1">
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-semibold text-gray-900">v1.0</span>
                      <span className="text-sm text-gray-500">2024-01-15 10:00</span>
                    </div>
                    <p className="text-sm text-gray-600">김개발님이 문서를 생성했습니다.</p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* 전체화면 모달 */}
      <DocumentFullscreenModal
        isOpen={isFullscreen}
        onClose={() => setIsFullscreen(false)}
        document={{
          title: document.title,
          author: document.author,
          updatedAt: document.updatedAt,
          content: document.content
        }}
      />
    </div>
  );
}
