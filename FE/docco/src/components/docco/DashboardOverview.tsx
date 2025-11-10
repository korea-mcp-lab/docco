import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import Card from '../common/Card';
import Button from '../common/Button';
import { getTypeIcon, getTypeName, getStatusBadge, getStatCards } from '../../utils/documentUtils';
import { getDocStatsByCategory, getDocs, getRecentDocs } from '../../api/docs';
import type { CategoryStat, Document } from '../../api/docs';
import { formatTimeAgo } from '../../utils/dateFormat';

export default function DashboardOverview() {
  const { teamId } = useParams();
  const navigate = useNavigate();
  const [categoryStats, setCategoryStats] = useState<CategoryStat[]>([]);
  const [statsLoading, setStatsLoading] = useState(true);
  const [recentDocuments, setRecentDocuments] = useState<Document[]>([]);
  const [recentlyCreated, setRecentlyCreated] = useState<Document[]>([]);
  const [recentlyModified, setRecentlyModified] = useState<Document[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);


  // 카테고리별 문서 통계 조회
  useEffect(() => {
    const fetchCategoryStats = async () => {
      if (!teamId) return;

      try {
        setStatsLoading(true);
        const stats = await getDocStatsByCategory(Number(teamId));
        setCategoryStats(stats);
      } catch (error) {
        console.error('카테고리별 통계 조회 실패:', error);
      } finally {
        setStatsLoading(false);
      }
    };

    fetchCategoryStats();
  }, [teamId]);

  // 문서 목록 조회
  useEffect(() => {
    const fetchDocuments = async () => {
      if (!teamId) return;

      try {
        setDocsLoading(true);
        
        // 최근 열람한 문서 API 사용
        const recent = await getRecentDocs(Number(teamId), 4);
        setRecentDocuments(recent);

        // 전체 문서 조회 (최근 7일)
        const allDocs = await getDocs({ 
          team_id: Number(teamId),
          day_before: 7
        });

        // 최근 생성된 문서 (생성일 기준 상위 4개)
        const created = [...allDocs]
          .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
          .slice(0, 4);
        setRecentlyCreated(created);

        // 최근 수정된 문서 (수정일 기준 상위 3개)
        const modified = [...allDocs]
          .sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())
          .slice(0, 3);
        setRecentlyModified(modified);

      } catch (error) {
        console.error('문서 목록 조회 실패:', error);
      } finally {
        setDocsLoading(false);
      }
    };

    fetchDocuments();
  }, [teamId]);

  // 카테고리별 문서 개수 가져오기
  const getCategoryCount = (category: string): number => {
    const stat = categoryStats.find(s => s.category === category);
    return stat ? stat.count : 0;
  };

  // 전체 문서 개수
  const totalDocs = categoryStats.reduce((sum, stat) => sum + stat.count, 0);

  // 통계 카드 설정
  const statCards = getStatCards().map(card => ({
    ...card,
    count: card.category ? getCategoryCount(card.category) : totalDocs
  }));

  return (
    <div className="p-6 space-y-6">
      {/* 헤더 영역 */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">대시보드</h1>
          <p className="text-gray-600 mt-1">프로젝트 문서와 활동을 한눈에 확인하세요</p>
        </div>
        <div className="flex flex-col items-end">
          <Button>
            <i className="ri-refresh-line mr-2"></i>
            문서 동기화
          </Button>
        </div>
      </div>

      {/* 상태 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        {statCards.map((card) => (
          <Card key={card.label}>
            <div className="flex items-center">
              <div className={`w-12 h-12 ${card.bgColor} rounded-lg flex items-center justify-center`}>
                <i className={`${card.icon} text-xl ${card.iconColor}`}></i>
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-600">{card.label}</p>
                <p className="text-2xl font-bold text-gray-900">
                  {statsLoading ? (
                    <i className="ri-loader-4-line animate-spin text-xl"></i>
                  ) : (
                    `${card.count} 개`
                  )}
                </p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {/* 콘텐츠 영역 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* 최근 열람한 문서 */}
        <Card className="lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">최근 열람한 문서</h2>
            {/* <Button variant="ghost" size="sm">
              전체 보기
            </Button> */}
          </div>
          {docsLoading ? (
            <div className="flex items-center justify-center py-12">
              <i className="ri-loader-4-line animate-spin text-4xl text-primary"></i>
            </div>
          ) : recentDocuments.length === 0 ? (
            <div className="text-center py-12 text-gray-500">
              {/* <i className="ri-file-list-line text-4xl"></i> */}
              <p className="text-sm mt-2">문서가 없습니다</p>
            </div>
          ) : (
            <div className="space-y-3">
              {recentDocuments.map((doc) => (
                <div 
                  key={doc.id} 
                  onClick={() => navigate(`/docco/${teamId}/${doc.category}/${doc.id}`)}
                  className="flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 cursor-pointer"
                >
                  <div className="flex items-center space-x-3">
                    <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                      <i className={`${getTypeIcon(doc.category)} text-gray-600`}></i>
                    </div>
                    <div>
                      <h3 className="font-medium text-gray-900">{doc.title}</h3>
                      <div className="flex items-center space-x-2 text-sm text-gray-500">
                        <span>{getTypeName(doc.category)}</span>
                        <span>•</span>
                        <span>{doc.source_type}</span>
                        <span>•</span>
                        <span>{formatTimeAgo(doc.updated_at)}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    {getStatusBadge(doc.status)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* 최근 생성된 문서 */}
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">최근 생성된 문서</h2>
          </div>
          {docsLoading ? (
            <div className="flex items-center justify-center py-8">
              <i className="ri-loader-4-line animate-spin text-2xl text-primary"></i>
            </div>
          ) : recentlyCreated.length === 0 ? (
            <div className="text-center py-8 text-gray-500">
              {/* <i className="ri-file-list-line text-4xl"></i> */}
              <p className="text-sm mt-2">문서가 없습니다</p>
            </div>
          ) : (
            <div className="space-y-3">
              {recentlyCreated.map((doc) => (
                <div 
                  key={doc.id} 
                  onClick={() => navigate(`/docco/${teamId}/${doc.category}/${doc.id}`)}
                  className="p-3 rounded-lg hover:bg-gray-50 cursor-pointer"
                >
                  <div className="flex items-center space-x-2 mb-1">
                    <i className={`${getTypeIcon(doc.category)} text-gray-600`}></i>
                    <h3 className="font-medium text-gray-900 text-sm line-clamp-1">{doc.title}</h3>
                  </div>
                  <div className="text-xs text-gray-500">
                    {doc.source_type} • {formatTimeAgo(doc.created_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* 최근 수정된 문서 */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">최근 수정된 문서</h2>
        </div>
        {docsLoading ? (
          <div className="flex items-center justify-center py-12">
            <i className="ri-loader-4-line animate-spin text-4xl text-primary"></i>
          </div>
        ) : recentlyModified.length === 0 ? (
          <div className="text-center py-12 text-gray-500">
              {/* <i className="ri-file-list-line text-4xl"></i> */}
              <p className="text-sm mt-2">문서가 없습니다</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {recentlyModified.map((doc) => (
              <div 
                key={doc.id} 
                onClick={() => navigate(`/docco/${teamId}/${doc.category}/${doc.id}`)}
                className="p-4 rounded-lg border border-gray-200 hover:border-gray-300 cursor-pointer"
              >
                <div className="flex items-center space-x-2 mb-2">
                  <i className={`${getTypeIcon(doc.category)} text-gray-600`}></i>
                  <span className="text-xs text-gray-500">{getTypeName(doc.category)}</span>
                </div>
                <h3 className="font-medium text-gray-900 mb-2 line-clamp-2">{doc.title}</h3>
                <div className="text-sm text-gray-500">
                  {doc.source_type} • {formatTimeAgo(doc.updated_at)}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
