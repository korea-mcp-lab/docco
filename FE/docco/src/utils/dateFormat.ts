/**
 * 날짜를 상대 시간으로 포맷팅 (예: "2시간 전", "3일 전")
 * API에서 받은 시간이 UTC라고 가정하고 로컬 시간과 비교
 */
export const formatTimeAgo = (dateString: string): string => {
  // API 응답 시간을 파싱 (UTC 또는 ISO 8601 형식)
  let date: Date;
  
  // 'Z'가 없는 경우 UTC로 간주하고 'Z' 추가
  if (dateString && !dateString.endsWith('Z') && !dateString.includes('+')) {
    date = new Date(dateString + 'Z');
  } else {
    date = new Date(dateString);
  }
  
  const now = new Date();
  const diffTime = Math.abs(now.getTime() - date.getTime());
  
  const diffMinutes = Math.floor(diffTime / (1000 * 60));
  const diffHours = Math.floor(diffTime / (1000 * 60 * 60));
  const diffDays = Math.floor(diffTime / (1000 * 60 * 60 * 24));
  const diffMonths = Math.floor(diffDays / 30);
  const diffYears = Math.floor(diffDays / 365);

  if (diffYears > 0) {
    return `${diffYears}년 전`;
  } else if (diffMonths > 0) {
    return `${diffMonths}개월 전`;
  } else if (diffDays > 0) {
    return `${diffDays}일 전`;
  } else if (diffHours > 0) {
    return `${diffHours}시간 전`;
  } else if (diffMinutes > 0) {
    return `${diffMinutes}분 전`;
  } else {
    return '방금 전';
  }
};

/**
 * 날짜를 YYYY-MM-DD 형식으로 포맷팅 (한국 시간 기준)
 */
export const formatDate = (dateString: string): string => {
  // API 응답 시간을 파싱 (UTC 또는 ISO 8601 형식)
  let date: Date;
  
  // 'Z'가 없는 경우 UTC로 간주하고 'Z' 추가
  if (dateString && !dateString.endsWith('Z') && !dateString.includes('+')) {
    date = new Date(dateString + 'Z');
  } else {
    date = new Date(dateString);
  }
  
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

/**
 * 날짜를 YYYY-MM-DD HH:mm 형식으로 포맷팅 (한국 시간 기준)
 */
export const formatDateTime = (dateString: string): string => {
  // API 응답 시간을 파싱 (UTC 또는 ISO 8601 형식)
  let date: Date;
  
  // 'Z'가 없는 경우 UTC로 간주하고 'Z' 추가
  if (dateString && !dateString.endsWith('Z') && !dateString.includes('+')) {
    date = new Date(dateString + 'Z');
  } else {
    date = new Date(dateString);
  }
  
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  return `${year}-${month}-${day} ${hours}:${minutes}`;
};

/**
 * 날짜를 한국 로케일 형식으로 포맷팅 (예: "2025.11.09")
 */
export const formatDateKorean = (dateString: string): string => {
  // API 응답 시간을 파싱 (UTC 또는 ISO 8601 형식)
  let date: Date;
  
  // 'Z'가 없는 경우 UTC로 간주하고 'Z' 추가
  if (dateString && !dateString.endsWith('Z') && !dateString.includes('+')) {
    date = new Date(dateString + 'Z');
  } else {
    date = new Date(dateString);
  }
  
  return date.toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone: 'Asia/Seoul'
  });
};
