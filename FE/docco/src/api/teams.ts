import apiClient from './config';

// 팀 인터페이스
export interface Team {
  id: number;              // 팀 ID
  teamCode: string;        // 팀 코드 (팀 이름)
  projectName: string;     // 프로젝트 이름
  description: string | null;  // 설명
  inviteCode: string;      // 초대 코드
  createdAt?: string;      // 생성 시간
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

// 팀 초대 URL 생성 요청 인터페이스
export interface InviteUrlResponse {
  status: string;
  data: {
    inviteUrl: string;
  };
}

// 팀 초대 URL 생성
export const createTeamInviteUrl = async (teamId: number): Promise<string> => {
  try {
    const response = await apiClient.post<InviteUrlResponse>(`/api/v1/teams/${teamId}/invite-url`);
    return response.data.data.inviteUrl;
  } catch (error) {
    console.error('초대 URL 생성 실패:', error);
    throw error;
  }
};

// 초대 코드로 팀 정보 조회
export const getTeamByInviteCode = async (inviteCode: string): Promise<Team> => {
  try {
    const response = await apiClient.get<{ status: string; data: Team }>(`/api/v1/teams/join/${inviteCode}`);
    return response.data.data;
  } catch (error) {
    console.error('팀 정보 조회 실패:', error);
    throw error;
  }
};

// 초대 코드로 팀 가입
export const joinTeamByInviteCode = async (inviteCode: string): Promise<Team> => {
  try {
    const response = await apiClient.post<{ status: string; data: Team }>(`/api/v1/teams/join/${inviteCode}`);
    return response.data.data;
  } catch (error) {
    console.error('팀 가입 실패:', error);
    throw error;
  }
};
