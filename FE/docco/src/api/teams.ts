import apiClient from './config';

// 팀 인터페이스
export interface Team {
  teamId: number;
  teamName: string;
  createdAt: string;
  description?: string;
}

// 팀 목록 응답 인터페이스
export interface TeamsResponse {
  status: string;
  data: Team[];
}

// 내가 속한 팀 목록 가져오기
export const getMyTeams = async (): Promise<Team[]> => {
  try {
    const response = await apiClient.get<TeamsResponse>('/api/v1/teams/');
    console.log('팀 목록 응답:', response.data);
    return response.data.data;
  } catch (error) {
    console.error('팀 목록 가져오기 실패:', error);
    throw error;
  }
};

// 팀 생성 요청 인터페이스
export interface CreateTeamRequest {
  teamCode: string;
  projectName: string;
  description?: string;
}

// 팀 생성
export const createTeam = async (
  teamCode: string,
  projectName: string,
  description?: string
): Promise<Team> => {
  try {
    const requestData: CreateTeamRequest = {
      teamCode,
      projectName,
    };
    
    // description이 있으면 추가
    if (description) {
      requestData.description = description;
    }

    const response = await apiClient.post<{ status: string; data: Team }>('/api/v1/teams/', requestData);
    return response.data.data;
  } catch (error) {
    console.error('팀 생성 실패:', error);
    throw error;
  }
};
