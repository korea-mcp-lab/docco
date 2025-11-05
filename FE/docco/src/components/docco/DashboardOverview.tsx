import Card from '../common/Card';
import Button from '../common/Button';
import { getTypeIcon, getTypeName, getStatusBadge } from '../../utils/documentUtils';

export default function DashboardOverview() {
  // 마지막 동기화 시간
  const lastSyncTime = '2025. 11. 05. 오전 10:28';

  // 최근 열람한 문서
  const recentDocuments = [
    {
      id: '1',
      title: '2024년 1분기 프로젝트 회고록',
      type: 'retrospective',
      lastModified: '2시간 전',
      author: '김개발',
      status: 'completed'
    },
    {
      id: '2',
      title: 'React 18 마이그레이션 가이드',
      type: 'technical',
      lastModified: '5시간 전',
      author: '이프론트',
      status: 'draft'
    },
    {
      id: '3',
      title: '주간 팀 미팅 - 2024.01.15',
      type: 'meeting',
      lastModified: '1일 전',
      author: '박매니저',
      status: 'completed'
    },
    {
      id: '4',
      title: 'API 설계 문서 v2.0',
      type: 'technical',
      lastModified: '2일 전',
      author: '최백엔드',
      status: 'review'
    },
  ];

  // 최근 생성된 문서
  const recentlyCreated = [
    {
      id: '5',
      title: '신규 기능 개발 계획서',
      type: 'technical',
      created: '3시간 전',
      author: '김개발'
    },
    {
      id: '6',
      title: '스프린트 리뷰 미팅',
      type: 'meeting',
      created: '1일 전',
      author: '박매니저'
    },
    {
      id: '7',
      title: '성능 최적화 회고',
      type: 'retrospective',
      created: '2일 전',
      author: '이프론트'
    }
  ];

  // 최근 수정된 문서
  const recentlyModified = [
    {
      id: '8',
      title: '데이터베이스 스키마 설계',
      type: 'technical',
      modified: '1시간 전',
      author: '최백엔드'
    },
    {
      id: '9',
      title: '월간 팀 회고록',
      type: 'retrospective',
      modified: '4시간 전',
      author: '김개발'
    },
    {
      id: '10',
      title: '클라이언트 미팅 노트',
      type: 'meeting',
      modified: '6시간 전',
      author: '박매니저'
    }
  ];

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
          <p className="text-xs text-gray-500 mt-2">
            마지막 동기화: {lastSyncTime}
          </p>
        </div>
      </div>

      {/* 상태 카드 */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <Card>
          <div className="flex items-center">
            <div className="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
              <i className="ri-file-text-line text-xl text-blue-600"></i>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">전체 문서</p>
              <p className="text-2xl font-bold text-gray-900">156</p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center">
              <i className="ri-team-line text-xl text-green-600"></i>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">회의록</p>
              <p className="text-2xl font-bold text-gray-900">45</p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
              <i className="ri-feedback-line text-xl text-purple-600"></i>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">회고록</p>
              <p className="text-2xl font-bold text-gray-900">23</p>
            </div>
          </div>
        </Card>

        <Card>
          <div className="flex items-center">
            <div className="w-12 h-12 bg-orange-100 rounded-lg flex items-center justify-center">
              <i className="ri-code-box-line text-xl text-orange-600"></i>
            </div>
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-600">기술문서</p>
              <p className="text-2xl font-bold text-gray-900">88</p>
            </div>
          </div>
        </Card>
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
          <div className="space-y-3">
            {recentDocuments.map((doc) => (
              <div key={doc.id} className="flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 cursor-pointer">
                <div className="flex items-center space-x-3">
                  <div className="w-8 h-8 bg-gray-100 rounded-lg flex items-center justify-center">
                    <i className={`${getTypeIcon(doc.type)} text-gray-600`}></i>
                  </div>
                  <div>
                    <h3 className="font-medium text-gray-900">{doc.title}</h3>
                    <div className="flex items-center space-x-2 text-sm text-gray-500">
                      <span>{getTypeName(doc.type)}</span>
                      <span>•</span>
                      <span>{doc.author}</span>
                      <span>•</span>
                      <span>{doc.lastModified}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center space-x-2">
                  {getStatusBadge(doc.status)}
                  {/* <i className="ri-arrow-right-s-line text-gray-400"></i> */}
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* 최근 생성된 문서 */}
        <Card>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">최근 생성된 문서</h2>
          </div>
          <div className="space-y-3">
            {recentlyCreated.map((doc) => (
              <div key={doc.id} className="p-3 rounded-lg hover:bg-gray-50 cursor-pointer">
                <div className="flex items-center space-x-2 mb-1">
                  <i className={`${getTypeIcon(doc.type)} text-gray-600`}></i>
                  <h3 className="font-medium text-gray-900 text-sm">{doc.title}</h3>
                </div>
                <div className="text-xs text-gray-500">
                  {doc.author} • {doc.created}
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* 최근 수정된 문서 */}
      <Card>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">최근 수정된 문서</h2>
          {/* <Button variant="ghost" size="sm">
            전체 보기
          </Button> */}
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {recentlyModified.map((doc) => (
            <div key={doc.id} className="p-4 rounded-lg border border-gray-200 hover:border-gray-300 cursor-pointer">
              <div className="flex items-center space-x-2 mb-2">
                <i className={`${getTypeIcon(doc.type)} text-gray-600`}></i>
                <span className="text-xs text-gray-500">{getTypeName(doc.type)}</span>
              </div>
              <h3 className="font-medium text-gray-900 mb-2">{doc.title}</h3>
              <div className="text-sm text-gray-500">
                {doc.author} • {doc.modified}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
