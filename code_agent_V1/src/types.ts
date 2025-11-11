// 공통 타입 정의

export interface ProgressEntry {
  timestamp: string;
  phase: string;
  task: string;
  files: string[];
  changes: string;
  status: "success" | "progress" | "failed";
}

