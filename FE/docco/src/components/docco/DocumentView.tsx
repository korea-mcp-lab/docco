import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Card from '../common/Card';
import Button from '../common/Button';
import Input from '../common/Input';
import { getTypeIcon, getTypeName, getStatusBadge } from '../../utils/documentUtils';

interface DocumentViewProps {
  documentType: string;
}

export default function DocumentView({ documentType }: DocumentViewProps) {
  const navigate = useNavigate();
  const { teamId } = useParams();
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('recent');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');

  // 문서 데이터 (예시)
  const getDocuments = () => {
    const allDocuments = [
      {
        id: '1',
        title: '2024년 1분기 프로젝트 회고록',
        type: 'retrospective',
        content: '이번 분기 동안 진행된 주요 프로젝트들에 대한 회고와 개선사항을 정리했습니다...',
        author: '김개발',
        lastModified: '2시간 전',
        tags: ['회고', '프로젝트', '개선사항'],
        status: 'completed'
      },
      {
        id: '2',
        title: 'React 18 마이그레이션 가이드',
        type: 'technical',
        content: 'React 18로 업그레이드하는 과정에서 발생할 수 있는 이슈들과 해결방법을 정리...',
        author: '이프론트',
        lastModified: '5시간 전',
        tags: ['React', '마이그레이션', '업그레이드'],
        status: 'draft'
      },
      {
        id: '3',
        title: '주간 팀 미팅 - 2024.01.15',
        type: 'meeting',
        content: '이번 주 진행사항과 다음 주 계획에 대해 논의했습니다...',
        author: '박매니저',
        lastModified: '1일 전',
        tags: ['미팅', '진행사항', '계획'],
        status: 'completed'
      },
      {
        id: '4',
        title: 'API 설계 문서 v2.0',
        type: 'technical',
        content: '새로운 API 엔드포인트 설계와 데이터 구조를 정의했습니다...',
        author: '최백엔드',
        lastModified: '2일 전',
        tags: ['API', '설계', '백엔드'],
        status: 'review'
      },
      {
        id: '5',
        title: '스프린트 회고 - Sprint 12',
        type: 'retrospective',
        content: '12번째 스프린트에서 달성한 목표와 개선점을 분석했습니다...',
        author: '김개발',
        lastModified: '3일 전',
        tags: ['스프린트', '회고', 'Agile'],
        status: 'completed'
      },
      {
        id: '6',
        title: '클라이언트 요구사항 정리',
        type: 'meeting',
        content: '클라이언트와의 미팅에서 논의된 새로운 요구사항들을 정리했습니다...',
        author: '박매니저',
        lastModified: '4일 전',
        tags: ['클라이언트', '요구사항', '미팅'],
        status: 'completed'
      }
    ];

    if (documentType === 'all') {
      return allDocuments;
    }
    return allDocuments.filter(doc => doc.type === documentType);
  };

  const documents = getDocuments();
  const filteredDocuments = documents.filter(doc =>
    doc.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    doc.content.toLowerCase().includes(searchQuery.toLowerCase()) ||
    doc.tags.some(tag => tag.toLowerCase().includes(searchQuery.toLowerCase()))
  );

  const handleDocumentClick = (documentId: string, docType: string) => {
    navigate(`/docco/${teamId}/${docType}/${documentId}`);
  };

  return (
    <div className="p-6 space-y-6">
      {/* 문서 타입별 헤더 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{getTypeName(documentType)}</h1>
          <p className="text-gray-600 mt-1">{filteredDocuments.length}개의 문서</p>
        </div>
        <Button>
          <i className="ri-add-line mr-2"></i>
          새 문서 작성
        </Button>
      </div>

      {/* 검색 및 필터 */}
      <Card>
        <div className="flex flex-col sm:flex-row gap-4 items-center justify-between">
          {/* 검색 */}
          <div className="flex-1 max-w-md">
            <Input
              placeholder="문서 검색..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              icon="ri-search-line"
            />
          </div>

          {/* 필터 */}
          <div className="flex items-center space-x-4">
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary pr-8"
            >
              <option value="recent">최근 수정순</option>
              <option value="title">제목순</option>
              <option value="author">작성자순</option>
            </select>
            
            <div className="flex bg-gray-100 rounded-lg p-1">
              <button
                onClick={() => setViewMode('grid')}
                className={`px-2 py-1 rounded-md transition-colors cursor-pointer ${
                  viewMode === 'grid' ? 'bg-white shadow-sm' : 'hover:bg-gray-200'
                }`}
              >
                <i className="ri-grid-line text-gray-600"></i>
              </button>
              <button
                onClick={() => setViewMode('list')}
                className={`px-2 py-1 rounded-md transition-colors cursor-pointer ${
                  viewMode === 'list' ? 'bg-white shadow-sm' : 'hover:bg-gray-200'
                }`}
              >
                <i className="ri-list-check text-gray-600"></i>
              </button>
            </div>
          </div>
        </div>
      </Card>

      {/* 문서 목록 */}
      {viewMode === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredDocuments.map((doc) => (
            <Card key={doc.id} hover onClick={() => handleDocumentClick(doc.id, doc.type)} className="cursor-pointer">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center space-x-2">
                  <i className={`${getTypeIcon(doc.type)} text-gray-600`}></i>
                  <span className="text-sm text-gray-500">{getTypeName(doc.type)}</span>
                </div>
                {getStatusBadge(doc.status)}
              </div>
              
              <h3 className="font-semibold text-gray-900 mb-2 line-clamp-2">{doc.title}</h3>
              <p className="text-gray-600 text-sm mb-4 line-clamp-3">{doc.content}</p>
              
              <div className="flex flex-wrap gap-1 mb-4">
                {doc.tags.slice(0, 3).map((tag) => (
                  <span key={tag} className="px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">
                    {tag}
                  </span>
                ))}
              </div>
              
              <div className="flex items-center justify-between text-sm text-gray-500">
                <span>{doc.author}</span>
                <span>{doc.lastModified}</span>
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <Card padding="none">
          <div className="divide-y divide-gray-200">
            {filteredDocuments.map((doc) => (
              <div 
                key={doc.id} 
                className="p-6 hover:bg-gray-50 cursor-pointer"
                onClick={() => handleDocumentClick(doc.id, doc.type)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <i className={`${getTypeIcon(doc.type)} text-gray-600`}></i>
                      <h3 className="font-semibold text-gray-900">{doc.title}</h3>
                      {getStatusBadge(doc.status)}
                    </div>
                    
                    <p className="text-gray-600 text-sm mb-3 line-clamp-2">{doc.content}</p>
                    
                    <div className="flex items-center justify-between">
                      <div className="flex flex-wrap gap-1">
                        {doc.tags.slice(0, 4).map((tag) => (
                          <span key={tag} className="px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">
                            {tag}
                          </span>
                        ))}
                      </div>
                      
                      <div className="flex items-center space-x-4 text-sm text-gray-500">
                        <span>{doc.author}</span>
                        <span>{doc.lastModified}</span>
                      </div>
                    </div>
                  </div>
                  
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {filteredDocuments.length === 0 && (
        <Card className="text-center py-12">
          <i className="ri-file-text-line text-4xl text-gray-300 mb-4"></i>
          <h3 className="text-lg font-medium text-gray-900 mb-2">문서가 없습니다</h3>
          <p className="text-gray-600 mb-4">
            {searchQuery ? '검색 조건에 맞는 문서를 찾을 수 없습니다.' : '아직 작성된 문서가 없습니다.'}
          </p>
          <Button>
            <i className="ri-add-line mr-2"></i>
            새 문서 작성
          </Button>
        </Card>
      )}
    </div>
  );
}
