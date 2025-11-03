export const getServiceInfo = (service: string) => {
  const serviceMap = {
    notion: {
      name: 'Notion',
      description: '문서 동기화 및 관리',
      icon: 'ri-notion-fill',
      bgColor: 'bg-black',
      placeholder: 'Notion API 토큰을 입력하세요 (secret_...)'
    },
    gitlab: {
      name: 'GitLab',
      description: '코드 저장소 연동',
      icon: 'ri-gitlab-fill',
      bgColor: 'bg-orange-500',
      placeholder: 'GitLab Personal Access Token을 입력하세요'
    },
    jira: {
      name: 'Jira',
      description: '이슈 및 프로젝트 관리',
      icon: 'ri-bug-line',
      bgColor: 'bg-blue-600',
      placeholder: 'Jira API 토큰을 입력하세요'
    }
  };
  return serviceMap[service as keyof typeof serviceMap];
};
