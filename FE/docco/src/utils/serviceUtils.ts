export const getServiceInfo = (service: string) => {
  const serviceMap = {
    notion: {
      name: 'Notion',
      description: '문서 동기화 및 관리',
      icon: 'ri-notion-fill',
      bgColor: 'bg-orange-500',
      placeholder: 'Notion API 토큰을 입력하세요',
      fields: [
        { name: 'api_token', label: 'API 토큰', placeholder: 'Notion API 토큰을 입력하세요', required: true }
      ]
    },
    github: {
      name: 'GitHub',
      description: '코드 저장소 연동',
      icon: 'ri-github-fill',
      bgColor: 'bg-gray-600',
      placeholder: 'GitHub 정보를 입력하세요',
      fields: [
        { name: 'api_token', label: 'API 토큰', placeholder: 'GitHub Personal Access Token을 입력하세요', required: true },
        { name: 'project_name', label: '프로젝트 URL', placeholder: 'https://github.com/username/repository', required: true }
      ]
    },
    jira: {
      name: 'JIRA',
      description: '프로젝트 관리 및 이슈 트래킹',
      icon: 'ri-task-line',
      bgColor: 'bg-blue-600',
      placeholder: 'JIRA 정보를 입력하세요',
      fields: [
        { name: 'api_token', label: 'API 토큰', placeholder: 'JIRA API 토큰을 입력하세요', required: true },
        { name: 'project_name', label: '프로젝트 Key', placeholder: 'S13P31A404', required: true }
      ]
    },
    mattermost: {
      name: 'Mattermost',
      description: '팀 커뮤니케이션 연동',
      icon: 'ri-message-3-fill',
      bgColor: 'bg-blue-500',
      placeholder: 'Mattermost 정보를 입력하세요',
      fields: [
        { name: 'channel_id', label: '채널 ID', placeholder: 'Mattermost 채널 ID를 입력하세요', required: true }
      ]
    },
    discord: {
      name: 'Discord',
      description: '디스코드 채널 연동',
      icon: 'ri-discord-fill',
      bgColor: 'bg-indigo-500',
      placeholder: 'Discord 정보를 입력하세요',
      fields: [
        { name: 'channel_id', label: '채널 ID', placeholder: 'Discord 채널 ID를 입력하세요', required: true },
        { name: 'webhook_url', label: 'Webhook URL', placeholder: 'Discord Webhook URL을 입력하세요', required: true }
      ]
    }
  };
  return serviceMap[service as keyof typeof serviceMap];
};
