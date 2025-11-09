import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Card from '../common/Card';
import Button from '../common/Button';
import Input from '../common/Input';
import { getTypeIcon, getTypeName, getStatusBadge } from '../../utils/documentUtils';
import { getDocs } from '../../api/docs';
import type { Document } from '../../api/docs';
import { formatTimeAgo } from '../../utils/dateFormat';

interface DocumentViewProps {
  documentType: string;
}

export default function DocumentView({ documentType }: DocumentViewProps) {
  const navigate = useNavigate();
  const { teamId } = useParams();
  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState('recent');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);

  // 문서 목록 조회
  useEffect(() => {
    const fetchDocuments = async () => {
      if (!teamId) return;

      try {
        setLoading(true);
        const params: {
          team_id: number;
          category?: string;
          day_before?: number;
        } = { 
          team_id: Number(teamId),
          day_before: 30 // 최근 30일
        };
        
        // documentType이 'all'이 아니면 category 필터 추가
        if (documentType !== 'all') {
          params.category = documentType;
        }

        const docs = await getDocs(params);
        
        // 정렬 적용
        const sortedDocs = [...docs];
        if (sortBy === 'recent') {
          sortedDocs.sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime());
        } else if (sortBy === 'title') {
          sortedDocs.sort((a, b) => a.title.localeCompare(b.title));
        }
        
        setDocuments(sortedDocs);
      } catch (error) {
        console.error('문서 목록 조회 실패:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchDocuments();
  }, [teamId, documentType, sortBy]);

  // 검색 필터링
  const filteredDocuments = documents.filter(doc =>
    doc.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    doc.content.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const handleDocumentClick = (documentId: number, docCategory: string) => {
    navigate(`/docco/${teamId}/${docCategory}/${documentId}`);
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
      {loading ? (
        <Card>
          <div className="flex justify-center items-center py-12">
            <i className="ri-loader-4-line animate-spin text-3xl text-gray-400"></i>
          </div>
        </Card>
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {filteredDocuments.map((doc) => (
            <Card key={doc.id} hover onClick={() => handleDocumentClick(doc.id, doc.category)} className="cursor-pointer">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center space-x-2">
                  <i className={`${getTypeIcon(doc.category)} text-gray-600`}></i>
                  <span className="text-sm text-gray-500">{getTypeName(doc.category)}</span>
                </div>
                {getStatusBadge(doc.status)}
              </div>
              
              <h3 className="font-semibold text-gray-900 mb-2 line-clamp-2">{doc.title}</h3>
              <p className="text-gray-600 text-sm mb-4 line-clamp-2 min-h-[2.5rem]">{doc.content}</p>
              
              <div className="flex items-center justify-between text-sm text-gray-500 mt-4">
                <span className="flex items-center space-x-1">
                  <i className="ri-folder-3-line"></i>
                  <span>{doc.source_type}</span>
                </span>
                <span>{formatTimeAgo(doc.updated_at)}</span>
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
                onClick={() => handleDocumentClick(doc.id, doc.category)}
              >
                <div className="flex items-center justify-between">
                  <div className="flex-1">
                    <div className="flex items-center space-x-3 mb-2">
                      <i className={`${getTypeIcon(doc.category)} text-gray-600`}></i>
                      <h3 className="font-semibold text-gray-900">{doc.title}</h3>
                      {getStatusBadge(doc.status)}
                    </div>
                    
                    <p className="text-gray-600 text-sm mb-3 line-clamp-2 min-h-[2.5rem]">{doc.content}</p>
                    
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-1 text-sm text-gray-500">
                        <i className="ri-folder-3-line"></i>
                        <span>{doc.source_type}</span>
                      </div>
                      
                      <div className="text-sm text-gray-500">
                        {formatTimeAgo(doc.updated_at)}
                      </div>
                    </div>
                  </div>
                  
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {!loading && filteredDocuments.length === 0 && (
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
