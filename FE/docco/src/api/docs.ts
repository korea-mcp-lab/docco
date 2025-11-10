import apiClient from './config';

// 카테고리별 문서 통계 인터페이스
export interface CategoryStat {
  category: string;
  count: number;
}

// 카테고리별 문서 통계 응답 인터페이스
export interface CategoryStatsResponse {
  status: string;
  data: CategoryStat[];
}

// 문서 인터페이스
export interface Document {
  id: number;
  title: string;
  content: string;
  source_url: string;
  source_type: string;
  category: string;
  status: string;
  team_id: number;
  created_at: string;
  updated_at: string;
}

// 문서 목록 응답 인터페이스
export interface DocumentsResponse {
  status: string;
  data: Document[];
}

// 문서 상세 응답 인터페이스
export interface DocumentDetailResponse {
  status: string;
  data: Document;
}

// 문서 목록 조회 파라미터
export interface GetDocsParams {
  team_id: number;
  category?: string;
  day_before?: number;
}

// 카테고리별 문서 통계 조회
export const getDocStatsByCategory = async (teamId: number): Promise<CategoryStat[]> => {
  try {
    const response = await apiClient.get<CategoryStatsResponse>(
      `/api/v1/docs/stat-category?team_id=${teamId}`
    );
    return response.data.data;
  } catch (error) {
    console.error('카테고리별 문서 통계 조회 실패:', error);
    return [];
  }
};

// 문서 목록 조회
export const getDocs = async (params: GetDocsParams): Promise<Document[]> => {
  try {
    const queryParams = new URLSearchParams();
    queryParams.append('team_id', params.team_id.toString());
    
    if (params.category) {
      queryParams.append('category', params.category);
    }
    if (params.day_before !== undefined) {
      queryParams.append('day_before', params.day_before.toString());
    }

    const url = `/api/v1/docs/?${queryParams.toString()}`;
    const response = await apiClient.get<DocumentsResponse>(url);
    
    return response.data.data;
  } catch (error) {
    console.error('문서 목록 조회 실패:', error);
    return [];
  }
};

// 최근 열람한 문서 조회
export const getRecentDocs = async (teamId: number, limit: number = 10): Promise<Document[]> => {
  try {
    const response = await apiClient.get<DocumentsResponse>(
      `/api/v1/docs/recent?team_id=${teamId}&limit=${limit}`
    );
    return response.data.data;
  } catch (error) {
    console.error('최근 열람 문서 조회 실패:', error);
    return [];
  }
};

// 문서 상세 조회
export const getDocumentDetail = async (documentId: number): Promise<Document | null> => {
  try {
    const response = await apiClient.get<DocumentDetailResponse>(
      `/api/v1/docs/${documentId}/detail`
    );
    
    return response.data.data;
  } catch (error) {
    console.error('문서 상세 조회 실패:', error);
    throw error;
  }
};

// 문서 수정 요청 인터페이스
export interface UpdateDocumentRequest {
  category?: string;
  content?: string;
  title?: string;
}

// 문서 수정
export const updateDocument = async (
  documentId: number,
  data: UpdateDocumentRequest
): Promise<Document> => {
  try {
    const response = await apiClient.patch<DocumentDetailResponse>(
      `/api/v1/docs/${documentId}`,
      data
    );
    
    return response.data.data;
  } catch (error) {
    console.error('문서 수정 실패:', error);
    throw error;
  }
};
