import * as vscode from "vscode";
import * as path from "path";
import { LangGraphSession } from "./langraphSession";
import { PlanPanel, PlanRunPayload } from "./planPanel";
import type { ChatResult, TaskResult } from "./langraphClient";

export function activate(context: vscode.ExtensionContext) {
  const disposable = vscode.commands.registerCommand("docco.chatPanel", () =>
    openChatPanel(context)
  );
  context.subscriptions.push(disposable);
}

function openChatPanel(context: vscode.ExtensionContext): void {
  const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
  if (!workspaceFolder) {
    vscode.window.showErrorMessage("워크스페이스를 열어주세요.");
    return;
  }

  const panel = vscode.window.createWebviewPanel(
    "doccoChat",
    "DocCo",
    vscode.ViewColumn.Beside,
    { enableScripts: true }
  );

  panel.webview.html = getWebviewHtml();

  const workspaceRoot = workspaceFolder.uri.fsPath;
  const session = new LangGraphSession(
    undefined,
    workspaceRoot,
    context.workspaceState
  );

  const postBot = (text: string) => postBotMessage(panel, text);
  let executeRequestFn:
    | ((userText: string, options?: { skipIntent?: boolean }) => Promise<void>)
    | undefined;

  const executePlanRunFromPanel = async (payload: PlanRunPayload) => {
    const runner = executeRequestFn;
    if (!runner) {
      vscode.window.showErrorMessage("Plan 실행 로직이 초기화되지 않았습니다.");
      PlanPanel.notifyRunResult({
        status: "error",
        message: "실행기가 준비되지 않았습니다.",
      });
      return;
    }

    const docsDir = vscode.Uri.file(path.join(workspaceRoot, "docs"));
    const planUri = vscode.Uri.file(
      path.join(workspaceRoot, "docs", "Plan.md")
    );
    const token = payload.token.trim();

    let succeeded = false;
    try {
      postBot("▶️ Plan 실행을 시작합니다...");

      await vscode.workspace.fs.createDirectory(docsDir);
      const contents = payload.markdown.endsWith("\n")
        ? payload.markdown
        : `${payload.markdown}\n`;
      await vscode.workspace.fs.writeFile(
        planUri,
        Buffer.from(contents, "utf8")
      );
      postBot("💾 최신 Plan.md를 저장했습니다.");

      await runner(`/plan-run ${token}`, { skipIntent: true });
      succeeded = true;
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      postBot(`❌ Plan 실행 준비 중 오류가 발생했습니다.\n\n\`${message}\``);
      vscode.window.showErrorMessage(`Plan 실행 실패: ${message}`);
      PlanPanel.notifyRunResult({ status: "error", message });
      return;
    }

    if (succeeded) {
      PlanPanel.notifyRunResult({ status: "success" });
    }
  };

  const handleServerResult = (result: ChatResult) => {
    if (result.progressLog && result.progressLog.length > 0) {
      result.progressLog.forEach((entry) => {
        if (entry?.trim()) {
          postBot(entry.trim());
        }
      });
    }

    if (result.planPreview) {
      PlanPanel.show(context, result.planPreview, executePlanRunFromPanel);
    }

    const output = result.output?.trim();
    if (output) {
      postBot(output);
    } else if (!result.planPreview) {
      postBot("⚠️ LangGraph에서 비어 있는 응답을 반환했습니다.");
    }

    if (result.taskResults && result.taskResults.length > 0) {
      handleTaskResults(result.taskResults);
    }

    if (result.traceId) {
      vscode.window.setStatusBarMessage(`DocCo Trace: ${result.traceId}`, 5000);
    }
  };

  const executeRequest = async (
    userText: string,
    options: { skipIntent?: boolean } = {}
  ): Promise<void> => {
    const trimmed = (userText ?? "").trim();
    if (!trimmed) {
      return;
    }

    if (!options.skipIntent) {
      const anticipatedIntent = detectIntent(trimmed);
      if (anticipatedIntent === "project") {
        postBot("🛠️ 프로젝트 템플릿 생성을 준비하고 있어요...");
      } else if (anticipatedIntent === "react") {
        postBot("🔍 React 프로젝트 구조를 분석하고 있어요...");
      } else if (anticipatedIntent === "plan") {
        postBot("🧭 Plan 모드를 준비하고 있어요...");
      }
    }

    await vscode.window.withProgress(
      {
        location: vscode.ProgressLocation.Window,
        title: "DocCo",
        cancellable: false,
      },
      async (progress) => {
        progress.report({ message: "LangGraph 요청 실행 중..." });

        try {
          const result = await session.send(trimmed, workspaceRoot);
          handleServerResult(result);
        } catch (error) {
          const message =
            error instanceof Error ? error.message : String(error);
          postBot(
            `❌ LangGraph 호출 중 오류가 발생했습니다.\n\n\`${message}\``
          );
        }
      }
    );
  };

  executeRequestFn = executeRequest;

  function handleTaskResults(taskResults: TaskResult[]): void {
    const successes = taskResults.filter(
      (task) => task.status === "success"
    ).length;
    const total = taskResults.length;

    panel.webview.postMessage({
      type: "plan-task-results",
      results: taskResults,
    });

    const summary =
      successes < total
        ? `⚠️ ${
            total - successes
          }개의 Task가 실패했습니다. Plan을 점검해주세요.`
        : `✅ 모든 Task를 성공적으로 완료했습니다. (${successes}/${total})`;

    PlanPanel.notifyRunResult({
      status: successes < total ? "error" : "success",
      message: summary,
    });
    if (successes < total) {
      const failures = taskResults.filter((task) => task.status === "failed");
      const failureSummary = failures
        .map((task) => `• ${task.task}: ${task.details ?? "결과 미상"}`)
        .join("\n");
      postBot(
        [
          "❌ 일부 Task가 실패했습니다.",
          failureSummary,
          "필요하면 Plan.md를 수정한 뒤 다시 실행해주세요.",
        ].join("\n")
      );
    } else {
      postBot(summary);
    }

    vscode.window.showInformationMessage(summary);
    panel.webview.postMessage({
      type: "plan-task-results-summary",
      message: summary,
    });
  }

  panel.webview.onDidReceiveMessage(async (msg) => {
    if (!msg) {
      return;
    }

    if (msg.type === "user") {
      const userText = (msg.text ?? "").trim();
      if (!userText) {
        return;
      }

      if (userText === "/clear") {
        await session.reset();
        panel.webview.postMessage({ type: "clear" });
        postBot("✅ 대화 기록을 모두 삭제했습니다.");
        return;
      }

      if (userText === "/reset") {
        await session.reset();
        postBot("♻️ LangGraph 세션을 초기화했습니다. 새롭게 시작해볼까요?");
        return;
      }

      if (userText === "/help") {
        postBot(getHelpMessage());
        return;
      }

      await executeRequest(userText);
      return;
    }
  });

  // 패널이 닫혀도 세션은 유지 (conversationId는 storage에 저장됨)
  // panel.onDidDispose()에서 session.reset() 제거
}

function postBotMessage(panel: vscode.WebviewPanel, text: string): void {
  panel.webview.postMessage({ type: "bot", text });
}

function getHelpMessage(): string {
  return `# 🤖 DocCo LangGraph 모드

- 자연어로 작업을 설명하면 LangGraph 에이전트가 분석하고 실행합니다.
- 필요 시 파일, 문서, 테스트 실행을 LangGraph가 직접 결정합니다.

## 사용 가능한 명령어
- \`/plan\` : 새로운 Plan을 생성하고 실행 플로우를 시작합니다.
- \`/reset\` : 현재 LangGraph 대화 세션 초기화
- \`/clear\` : 패널의 채팅 로그 및 localStorage 초기화
- \`/help\` : 이 도움말 표시

그 외 입력은 모두 LangGraph 서버로 전달됩니다.`;
}

function getWebviewHtml(): string {
  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    
    body {
      display: flex;
      flex-direction: column;
      height: 100vh;
      background: #1e1e1e;
      color: #d4d4d4;
      font-family: 'Consolas', monospace;
      overflow: hidden;
    }
    
    #header {
      flex-shrink: 0;
      padding: 20px;
      border-bottom: 1px solid #3e3e42;
    }
    
    #header h2 {
      margin-bottom: 5px;
    }
    
    #header p {
      color: #888;
      font-size: 12px;
    }
    
    #log {
      flex: 1;
      overflow-y: auto;
      padding: 20px;
    }
    
    .message {
      margin: 15px 0;
      padding: 10px 15px;
      border-radius: 5px;
      white-space: pre-wrap;
      word-wrap: break-word;
    }
    
    .user {
      background: #264f78;
      text-align: right;
      margin-left: 20%;
    }
    
    .bot {
      background: #1a1a1a;
      margin-right: 20%;
    }
    
    .input-container {
      flex-shrink: 0;
      padding: 15px;
      background: #2d2d30;
      border-top: 1px solid #3e3e42;
      display: flex;
      gap: 10px;
    }
    
    #input {
      flex: 1;
      padding: 10px;
      background: #3c3c3c;
      color: #d4d4d4;
      border: 1px solid #3e3e42;
      border-radius: 3px;
      font-size: 14px;
    }
    
    button {
      padding: 10px 20px;
      background: #0e639c;
      color: white;
      border: none;
      border-radius: 3px;
      cursor: pointer;
      font-weight: bold;
    }
    
    button:hover {
      background: #1177bb;
    }

  </style>
</head>
<body>
  <div id="header">
    <h2>📝 DocCo</h2>
    <p>LangGraph 기반 자동화 에이전트</p>
  </div>
  
  <div id="log"></div>

  <div class="input-container">
    <input type="text" id="input" placeholder="자연어로 지시하거나 /help 입력" />
    <button onclick="send()">Send</button>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    const log = document.getElementById('log');
    const input = document.getElementById('input');
    function saveMessage(role, text) {
      try {
        const messages = JSON.parse(localStorage.getItem('docco-chat') || '[]');
        messages.push({ role, text, time: Date.now() });
        localStorage.setItem('docco-chat', JSON.stringify(messages));
      } catch (e) {
        console.error('localStorage save error:', e);
      }
    }

    function send() {
      const text = input.value.trim();
      if (!text) return;

      append('user', text);
      saveMessage('user', text);
      input.value = '';

      vscode.postMessage({ type: 'user', text });
    }

    function append(role, text) {
      const div = document.createElement('div');
      div.className = 'message ' + role;
      div.textContent = text;
      log.appendChild(div);
      log.scrollTop = log.scrollHeight;
    }

    window.addEventListener('message', e => {
      if (e.data?.type === 'bot') {
        append('bot', e.data.text);
        saveMessage('bot', e.data.text);
      }
      
      if (e.data?.type === 'clear') {
        localStorage.removeItem('docco-chat');
        log.innerHTML = '';
      }
    });

    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') send();
    });

    window.addEventListener('DOMContentLoaded', () => {
      try {
        const saved = JSON.parse(localStorage.getItem('docco-chat') || '[]');
        saved.forEach(m => append(m.role, m.text));
      } catch (e) {
        console.error('localStorage load error:', e);
      }
    });
  </script>
</body>
</html>`;
}

function detectIntent(text: string): "project" | "react" | "plan" | "general" {
  const normalized = text.toLowerCase();
  if (normalized === "/plan") {
    return "plan";
  }
  const projectKeywords = [
    "프로젝트 생성",
    "템플릿",
    "starter",
    "scaffold",
    "초기화",
    "새 프로젝트",
  ];
  const reactKeywords = ["react", "리액트", "폴더 구조", "라우팅", "분석"];

  if (projectKeywords.some((kw) => normalized.includes(kw))) {
    return "project";
  }
  if (reactKeywords.some((kw) => normalized.includes(kw))) {
    return "react";
  }
  return "general";
}

export function deactivate(): void {
  // no-op
}
