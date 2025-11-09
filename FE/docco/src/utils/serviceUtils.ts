export const getServiceInfo = (service: string) => {
  const serviceMap = {
    notion: {
      name: 'Notion',
      description: '문서 동기화 및 관리',
      icon: 'ri-notion-fill',
      bgColor: 'bg-orange-500',
      placeholder: 'Notion API 토큰을 입력하세요'
    },
    github: {
      name: 'GitHub',
      description: '코드 저장소 연동',
      icon: 'ri-github-fill',
      bgColor: 'bg-gray-600',
      placeholder: 'GitHub Personal Access Token을 입력하세요'
    },
    mattermost: {
      name: 'Mattermost',
      description: '팀 커뮤니케이션 연동',
      icon: 'ri-message-3-fill',
      bgColor: 'bg-blue-500',
      placeholder: 'Mattermost API 토큰을 입력하세요'
    }
  };
  return serviceMap[service as keyof typeof serviceMap];
};
