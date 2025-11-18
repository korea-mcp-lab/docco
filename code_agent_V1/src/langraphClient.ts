import * as vscode from "vscode";

export interface ChatPayload {
  input: string;
  conversationId?: string;
  workspace?: string;
}

export interface TaskResult {
  task: string;
  status: string;
  details?: string;
}

export interface PlanPhasePreview {
  phase: string;
  items: string[];
}

export interface PlanPreview {
  goal?: string;
  planMarkdown: string;
  planToken: string;
  tasks?: PlanPhasePreview[];
  generatedAt?: string;
}

export interface FileDiffLine {
  type: "added" | "removed" | "unchanged";
  content: string;
}

export interface FileDiffHunk {
  old_start: number;
  old_lines: number;
  new_start: number;
  new_lines: number;
  lines: FileDiffLine[];
}

export interface FileChange {
  file_path: string;
  old_content: string;
  new_content: string;
  diff: FileDiffHunk[];
}

export interface ChatResult {
  output: string;
  conversationId?: string;
  traceId?: string;
  taskResults?: TaskResult[];
  progressLog?: string[];
  planPreview?: PlanPreview;
  fileChanges?: FileChange[];
}

interface LangGraphClientOptions {
  baseUrl?: string;
  timeoutMs?: number;
}

export class LangGraphClient {
  private readonly baseUrl: string;
  private readonly timeoutMs: number;
  private readonly planRunTimeoutMs: number;

  constructor(options: LangGraphClientOptions = {}) {
    const config = vscode.workspace.getConfiguration("docco");
    this.baseUrl =
      options.baseUrl ??
      config.get<string>("langgraphServerUrl") ??
      "http://127.0.0.1:8000";
    this.timeoutMs =
      options.timeoutMs ?? config.get<number>("langgraphTimeoutMs") ?? 90000;
    this.planRunTimeoutMs = Math.max(
      this.timeoutMs,
      config.get<number>("langgraphPlanRunTimeoutMs") ?? 300000
    );
  }

  async chat(payload: ChatPayload): Promise<ChatResult> {
    const controller = new AbortController();
    const timeoutMs = this.resolveTimeout(payload.input);
    const timeout = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(`${this.baseUrl}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          input: payload.input,
          conversation_id: payload.conversationId,
          workspace: payload.workspace,
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(`LangGraph 호출 실패 (${response.status}): ${text}`);
      }

      const raw = (await response.json()) as {
        output: string;
        conversation_id?: string;
        trace_id?: string;
        task_results?: Array<Record<string, string>>;
        progress_log?: string[];
        plan_preview?: {
          goal?: string;
          plan_markdown?: string;
          plan_token?: string;
          tasks?: Array<{ phase?: string; items?: string[] }>;
          generated_at?: string;
        };
        file_changes?: Array<{
          file_path: string;
          old_content: string;
          new_content: string;
          diff: Array<{
            old_start: number;
            old_lines: number;
            new_start: number;
            new_lines: number;
            lines: Array<{ type: string; content: string }>;
          }>;
        }>;
      };

      const taskResults = raw.task_results?.map<TaskResult>((item) => ({
        task: item.task ?? "",
        status: item.status ?? "unknown",
        ...(item.details ? { details: item.details } : {}),
      }));

      const progressLog =
        raw.progress_log?.filter((entry) => !!entry?.trim()) ?? undefined;

      const planPreview = raw.plan_preview
        ? {
            ...(raw.plan_preview.goal ? { goal: raw.plan_preview.goal } : {}),
            planMarkdown: raw.plan_preview.plan_markdown ?? "",
            planToken: raw.plan_preview.plan_token ?? "",
            ...(raw.plan_preview.tasks
              ? {
                  tasks: raw.plan_preview.tasks
                    .map((task) => ({
                      phase: task.phase ?? "",
                      items: task.items ?? [],
                    }))
                    .filter((task) => task.phase || task.items.length > 0),
                }
              : {}),
            ...(raw.plan_preview.generated_at
              ? { generatedAt: raw.plan_preview.generated_at }
              : {}),
          }
        : undefined;

      const fileChanges = raw.file_changes?.map<FileChange>((change) => ({
        file_path: change.file_path,
        old_content: change.old_content,
        new_content: change.new_content,
        diff: change.diff.map((hunk) => ({
          old_start: hunk.old_start,
          old_lines: hunk.old_lines,
          new_start: hunk.new_start,
          new_lines: hunk.new_lines,
          lines: hunk.lines.map((line) => ({
            type: line.type as "added" | "removed" | "unchanged",
            content: line.content,
          })),
        })),
      }));

      const result: ChatResult = {
        output: raw.output,
        ...(raw.conversation_id ? { conversationId: raw.conversation_id } : {}),
        ...(raw.trace_id ? { traceId: raw.trace_id } : {}),
        ...(taskResults ? { taskResults } : {}),
        ...(progressLog ? { progressLog } : {}),
        ...(planPreview ? { planPreview } : {}),
        ...(fileChanges ? { fileChanges } : {}),
      };

      return result;
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") {
        throw new Error("LangGraph 서버 응답 시간이 초과되었습니다.");
      }
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  async chatStream(
    payload: ChatPayload,
    onProgress: (message: string) => void
  ): Promise<ChatResult> {
    const controller = new AbortController();
    const timeoutMs = this.resolveTimeout(payload.input);
    const timeout = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const response = await fetch(`${this.baseUrl}/chat/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          input: payload.input,
          conversation_id: payload.conversationId,
          workspace: payload.workspace,
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(`LangGraph 스트리밍 호출 실패 (${response.status}): ${text}`);
      }

      if (!response.body) {
        throw new Error("응답 본문이 없습니다.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finalResult: ChatResult | undefined;

      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) {
            break;
          }

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() || ""; // 마지막 불완전한 라인은 버퍼에 보관

          for (const line of lines) {
            if (!line.trim()) {
              continue;
            }

            try {
              const parsed = JSON.parse(line) as {
                type: "progress" | "result" | "error";
                message?: string;
                data?: {
                  output: string;
                  conversation_id?: string;
                  trace_id?: string;
                  task_results?: Array<Record<string, string>>;
                  progress_log?: string[];
                  plan_preview?: {
                    goal?: string;
                    plan_markdown?: string;
                    plan_token?: string;
                    tasks?: Array<{ phase?: string; items?: string[] }>;
                    generated_at?: string;
                  };
                  file_changes?: Array<{
                    file_path: string;
                    old_content: string;
                    new_content: string;
                    diff: Array<{
                      old_start: number;
                      old_lines: number;
                      new_start: number;
                      new_lines: number;
                      lines: Array<{ type: string; content: string }>;
                    }>;
                  }>;
                };
              };

              if (parsed.type === "progress" && parsed.message) {
                onProgress(parsed.message);
              } else if (parsed.type === "result" && parsed.data) {
                const data = parsed.data;
                const taskResults: TaskResult[] | undefined = data.task_results?.map((item: Record<string, string>) => ({
                  task: item.task ?? "",
                  status: item.status ?? "unknown",
                  ...(item.details ? { details: item.details } : {}),
                }));

                const progressLog: string[] | undefined =
                  data.progress_log?.filter((entry: string) => !!entry?.trim()) ?? undefined;

                const planPreview = data.plan_preview
                  ? {
                      ...(data.plan_preview.goal ? { goal: data.plan_preview.goal } : {}),
                      planMarkdown: data.plan_preview.plan_markdown ?? "",
                      planToken: data.plan_preview.plan_token ?? "",
                      ...(data.plan_preview.tasks
                        ? {
                            tasks: data.plan_preview.tasks
                              .map((task: { phase?: string; items?: string[] }) => ({
                                phase: task.phase ?? "",
                                items: task.items ?? [],
                              }))
                              .filter((task: { phase: string; items: string[] }) => task.phase || task.items.length > 0),
                          }
                        : {}),
                      ...(data.plan_preview.generated_at
                        ? { generatedAt: data.plan_preview.generated_at }
                        : {}),
                    }
                  : undefined;

                const fileChanges: FileChange[] | undefined = data.file_changes?.map((change: {
                  file_path: string;
                  old_content: string;
                  new_content: string;
                  diff: Array<{
                    old_start: number;
                    old_lines: number;
                    new_start: number;
                    new_lines: number;
                    lines: Array<{ type: string; content: string }>;
                  }>;
                }) => ({
                  file_path: change.file_path,
                  old_content: change.old_content,
                  new_content: change.new_content,
                  diff: change.diff.map((hunk: {
                    old_start: number;
                    old_lines: number;
                    new_start: number;
                    new_lines: number;
                    lines: Array<{ type: string; content: string }>;
                  }) => ({
                    old_start: hunk.old_start,
                    old_lines: hunk.old_lines,
                    new_start: hunk.new_start,
                    new_lines: hunk.new_lines,
                    lines: hunk.lines.map((line: { type: string; content: string }) => ({
                      type: line.type as "added" | "removed" | "unchanged",
                      content: line.content,
                    })),
                  })),
                }));

                finalResult = {
                  output: data.output,
                  ...(data.conversation_id ? { conversationId: data.conversation_id } : {}),
                  ...(data.trace_id ? { traceId: data.trace_id } : {}),
                  ...(taskResults ? { taskResults } : {}),
                  ...(progressLog ? { progressLog } : {}),
                  ...(planPreview ? { planPreview } : {}),
                  ...(fileChanges ? { fileChanges } : {}),
                };
              } else if (parsed.type === "error") {
                throw new Error(parsed.message || "스트리밍 중 오류가 발생했습니다.");
              }
            } catch (parseError) {
              // JSON 파싱 오류는 무시하고 계속 진행
              console.error("JSON 파싱 오류:", parseError, "라인:", line);
            }
          }
        }

        // 버퍼에 남은 데이터 처리
        if (buffer.trim()) {
          try {
            const parsed = JSON.parse(buffer);
            if (parsed.type === "progress" && parsed.message) {
              onProgress(parsed.message);
            } else if (parsed.type === "result" && parsed.data) {
              // finalResult 업데이트 (위와 동일한 로직)
              const data = parsed.data;
              const taskResults: TaskResult[] | undefined = data.task_results?.map((item: Record<string, string>) => ({
                task: item.task ?? "",
                status: item.status ?? "unknown",
                ...(item.details ? { details: item.details } : {}),
              }));

              const progressLog: string[] | undefined =
                data.progress_log?.filter((entry: string) => !!entry?.trim()) ?? undefined;

              const planPreview = data.plan_preview
                ? {
                    ...(data.plan_preview.goal ? { goal: data.plan_preview.goal } : {}),
                    planMarkdown: data.plan_preview.plan_markdown ?? "",
                    planToken: data.plan_preview.plan_token ?? "",
                    ...(data.plan_preview.tasks
                      ? {
                          tasks: data.plan_preview.tasks
                            .map((task: { phase?: string; items?: string[] }) => ({
                              phase: task.phase ?? "",
                              items: task.items ?? [],
                            }))
                            .filter((task: { phase: string; items: string[] }) => task.phase || task.items.length > 0),
                        }
                      : {}),
                    ...(data.plan_preview.generated_at
                      ? { generatedAt: data.plan_preview.generated_at }
                      : {}),
                  }
                : undefined;

              const fileChanges: FileChange[] | undefined = data.file_changes?.map((change: {
                file_path: string;
                old_content: string;
                new_content: string;
                diff: Array<{
                  old_start: number;
                  old_lines: number;
                  new_start: number;
                  new_lines: number;
                  lines: Array<{ type: string; content: string }>;
                }>;
              }) => ({
                file_path: change.file_path,
                old_content: change.old_content,
                new_content: change.new_content,
                diff: change.diff.map((hunk: {
                  old_start: number;
                  old_lines: number;
                  new_start: number;
                  new_lines: number;
                  lines: Array<{ type: string; content: string }>;
                }) => ({
                  old_start: hunk.old_start,
                  old_lines: hunk.old_lines,
                  new_start: hunk.new_start,
                  new_lines: hunk.new_lines,
                  lines: hunk.lines.map((line: { type: string; content: string }) => ({
                    type: line.type as "added" | "removed" | "unchanged",
                    content: line.content,
                  })),
                })),
              }));

              finalResult = {
                output: data.output,
                ...(data.conversation_id ? { conversationId: data.conversation_id } : {}),
                ...(data.trace_id ? { traceId: data.trace_id } : {}),
                ...(taskResults ? { taskResults } : {}),
                ...(progressLog ? { progressLog } : {}),
                ...(planPreview ? { planPreview } : {}),
                ...(fileChanges ? { fileChanges } : {}),
              };
            }
          } catch (parseError) {
            console.error("버퍼 데이터 파싱 오류:", parseError);
          }
        }

        if (!finalResult) {
          throw new Error("최종 결과를 받지 못했습니다.");
        }

        return finalResult;
      } finally {
        reader.releaseLock();
      }
    } catch (error) {
      if (error instanceof Error && error.name === "AbortError") {
        throw new Error("LangGraph 서버 응답 시간이 초과되었습니다.");
      }
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }

  private resolveTimeout(rawInput: string): number {
    const normalized = (rawInput ?? "").trim().toLowerCase();
    return normalized.startsWith("/plan-run")
      ? this.planRunTimeoutMs
      : this.timeoutMs;
  }
}
