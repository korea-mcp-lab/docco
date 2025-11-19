// 문서 타입에 따른 아이콘 매핑 유틸 함수
export const getTypeIcon = (type: string) => {
  switch (type) {
    case 'meeting':
      return 'ri-team-line';
    case 'retrospective':
      return 'ri-feedback-line';
    case 'technical':
      return 'ri-code-box-line';
    case 'spec':
      return 'ri-file-chart-line';
    default:
      return 'ri-file-text-line';
  }
};

// 문서 타입에 따른 이름 매핑 유틸 함수
export const getTypeName = (type: string) => {
  switch (type) {
    case 'meeting':
      return '회의록';
    case 'retrospective':
      return '회고록';
    case 'technical':
      return '기술문서';
    case 'spec':
      return '스펙 문서';
      case 'guide':
        return '가이드 문서';
    default:
      return '전체 문서';
  }
};

// 문서 상태에 따른 배지 컴포넌트 반환 유틸 함수
export const getStatusBadge = (status: string) => {
  switch (status) {
    case 'completed':
      return <span className="px-2 py-1 text-xs bg-green-100 text-green-800 rounded-full">완료</span>;
    case 'draft':
      return <span className="px-2 py-1 text-xs bg-yellow-100 text-yellow-800 rounded-full">초안</span>;
    case 'editing':
      return <span className="px-2 py-1 text-xs bg-blue-100 text-blue-800 rounded-full">검토중</span>;
    default:
      return null;
  }
};

// 통계 카드 설정
export interface StatCard {
  label: string;
  category: string | null;
  bgColor: string;
  iconColor: string;
  icon: string;
}

export const getStatCards = (): StatCard[] => [
  {
    label: '전체 문서',
    category: null,
    bgColor: 'bg-blue-100',
    iconColor: 'text-blue-600',
    icon: 'ri-file-text-line'
  },
  {
    label: '회의록',
    category: 'meeting',
    bgColor: 'bg-green-100',
    iconColor: 'text-green-600',
    icon: 'ri-team-line'
  },
  {
    label: '회고록',
    category: 'retrospective',
    bgColor: 'bg-purple-100',
    iconColor: 'text-purple-600',
    icon: 'ri-feedback-line'
  },
  {
    label: '기술문서',
    category: 'technical',
    bgColor: 'bg-orange-100',
    iconColor: 'text-orange-600',
    icon: 'ri-code-box-line'
  }
];
