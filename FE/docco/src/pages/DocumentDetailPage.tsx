import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Header from '../components/layout/Header';
import Card from '../components/common/Card';
import Button from '../components/common/Button';
import DocumentFullscreenModal from '../components/document/DocumentFullscreenModal';
import DocumentEditModal from '../components/document/DocumentEditModal';
import MarkdownRenderer from '../components/document/MarkdownRenderer';
import { getTypeName, getStatusBadge } from '../utils/documentUtils';
import { getDocumentDetail, updateDocument } from '../api/docs';
import type { Document } from '../api/docs';
import { formatDateKorean } from '../utils/dateFormat';

export default function DocumentDetailPage() {
  const navigate = useNavigate();
  const { teamId, documentType, documentId } = useParams();
  const [activeTab, setActiveTab] = useState('content');
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [document, setDocument] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);

  // 문서 상세 데이터 조회
  useEffect(() => {
    const fetchDocument = async () => {
      if (!documentId) return;

      try {
        setLoading(true);
        const doc = await getDocumentDetail(Number(documentId));
        setDocument(doc);
      } catch (error) {
        console.error('문서 상세 조회 실패:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchDocument();
  }, [documentId]);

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
    setIsEditModalOpen(true);
  };

  const handleSaveDocument = async (data: { title: string; category: string; content: string }) => {
    if (!documentId) return;

    try {
      const updatedDoc = await updateDocument(Number(documentId), data);
      setDocument(updatedDoc);
      alert('문서가 성공적으로 수정되었습니다.');
    } catch (error) {
      console.error('문서 수정 실패:', error);
      throw error;
    }
  };

//   const handleDownload = () => {
//     alert('다운로드 기능');
//   };

//   const handlePrint = () => {
//     window.print();
//   };

  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Header teamId={teamId} />
        <div className="max-w-6xl mx-auto p-6 flex items-center justify-center min-h-[60vh]">
          <i className="ri-loader-4-line animate-spin text-6xl text-primary"></i>
        </div>
      </div>
    );
  }

  if (!document) {
    return (
      <div className="min-h-screen bg-gray-50">
        <Header teamId={teamId} />
        <div className="max-w-6xl mx-auto p-6">
          <Card className="text-center py-12">
            <i className="ri-file-damage-line text-6xl text-gray-300 mb-4"></i>
            <h3 className="text-xl font-medium text-gray-900 mb-2">문서를 찾을 수 없습니다</h3>
            <p className="text-gray-600 mb-6">문서가 삭제되었거나 접근 권한이 없습니다.</p>
            <Button onClick={() => navigate(`/docco/${teamId}?type=${documentType}`)}>
              <i className="ri-arrow-left-line mr-2"></i>
              목록으로 돌아가기
            </Button>
          </Card>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <Header 
        teamId={teamId}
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
              <div className="flex-1">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-2 mb-2">
                    <span className="px-2 py-1 text-xs font-medium bg-orange-100 text-orange-700 rounded">
                      {getTypeName(document.category)}
                    </span>
                  </div>
                  <div>
                    {getStatusBadge(document.status)}
                  </div>
                </div>
                <h1 className="text-2xl font-bold text-gray-900 mb-6">{document.title}</h1>
                
                <div className="flex items-center space-x-6 text-sm text-gray-500">
                  <div className="flex items-center">
                    <i className="ri-calendar-line mr-1"></i>
                    <span>작성일: {formatDateKorean(document.created_at)}</span>
                  </div>
                  <div className="flex items-center">
                    <i className="ri-time-line mr-1"></i>
                    <span>수정일: {formatDateKorean(document.updated_at)}</span>
                  </div>
                </div>
              </div>
            </div>
          </Card>
        </div>

        {/* 원본 문서 영역 */}
        {document.source_url && (
          <Card className="mb-6">
            <div className="flex items-center space-x-2 mb-4">
              <h3 className="text-md font-semibold text-gray-900">원본 문서</h3>
              <span className="px-2 py-1 text-xs font-medium bg-gray-100 text-gray-700 rounded">
                {document.source_type}
              </span>
            </div>
            <div className="space-y-2">
              <a
                href={document.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer group"
              >
                <div className="flex items-center space-x-3">
                  <div className="w-10 h-10 bg-blue-100 rounded flex items-center justify-center">
                    <i className="ri-link text-blue-600"></i>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-gray-900 group-hover:text-primary">원본 보기</p>
                    <p className="text-xs text-gray-500 truncate max-w-md">{document.source_url}</p>
                  </div>
                </div>
                <i className="ri-external-link-line text-gray-400 group-hover:text-primary"></i>
              </a>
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
          content: document.content
        }}
      />

      {/* 편집 모달 */}
      <DocumentEditModal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        document={document}
        onSave={handleSaveDocument}
      />
    </div>
  );
}
