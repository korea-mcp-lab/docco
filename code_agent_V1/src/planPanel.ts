import * as vscode from "vscode";

export interface PlanPreviewState {
  goal?: string;
  planMarkdown: string;
  planToken: string;
  generatedAt?: string;
  summary?: string;
}

export interface PlanRunPayload {
  markdown: string;
  token: string;
}

type PlanRunHandler = (payload: PlanRunPayload) => Promise<void> | void;

export class PlanPanel {
  private static instance: PlanPanel | undefined;

  static show(
    context: vscode.ExtensionContext,
    preview: PlanPreviewState,
    onRun: PlanRunHandler
  ): void {
    if (!PlanPanel.instance) {
      PlanPanel.instance = new PlanPanel(context, onRun);
    }
    PlanPanel.instance.update(preview);
    PlanPanel.instance.reveal();
  }

  static notifyRunResult(payload: { status: "success" | "error"; message?: string }): void {
    PlanPanel.instance?.postMessage({ type: "run-plan-result", ...payload });
  }

  private readonly panel: vscode.WebviewPanel;
  private readonly disposables: vscode.Disposable[] = [];
  private currentState: PlanPreviewState | undefined;

  private constructor(
    context: vscode.ExtensionContext,
    private readonly onRun: PlanRunHandler
  ) {
    this.panel = vscode.window.createWebviewPanel(
      "doccoPlan",
      "DocCo Plan",
      { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true },
      {
        enableScripts: true,
        retainContextWhenHidden: true,
      }
    );

    this.panel.iconPath = vscode.Uri.joinPath(context.extensionUri, "media", "plan.svg");

    this.panel.onDidDispose(() => this.dispose(), null, this.disposables);

    this.panel.webview.onDidReceiveMessage(
      async (message) => {
        if (!message || typeof message !== "object") {
          return;
        }

        if (message.type === "run-plan") {
          const markdown = typeof message.markdown === "string" ? message.markdown : "";
          const token = typeof message.token === "string" ? message.token : "";
          if (!token.trim()) {
            void vscode.window.showWarningMessage("Plan 토큰을 찾지 못했습니다. 다시 시도해주세요.");
            return;
          }
          await this.onRun({ markdown, token });
        }
      },
      null,
      this.disposables
    );

    this.render();
  }

  update(preview: PlanPreviewState): void {
    this.currentState = preview;
    this.render();
  }

  postMessage(message: unknown): void {
    this.panel.webview.postMessage(message);
  }

  reveal(): void {
    if (this.panel.visible) {
      return;
    }
    this.panel.reveal(vscode.ViewColumn.Beside, true);
  }

  private render(): void {
    const state = this.currentState;
    const goal = state?.goal ?? "";
    const markdown = state?.planMarkdown ?? "";
    const token = state?.planToken ?? "";
    const generatedAt = state?.generatedAt ?? "";
    const hasPlan = Boolean(markdown.trim());
    const lastSummary = state?.summary ?? "";

    const nonce = Date.now().toString();

    this.panel.webview.html = `<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}';" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DocCo Plan</title>
  <style>
    :root {
      color-scheme: dark;
      font-family: 'Segoe UI', sans-serif;
    }
    body {
      margin: 0;
      padding: 0;
      background: #1e1e1e;
      color: #d4d4d4;
      display: flex;
      flex-direction: column;
      height: 100vh;
    }
    header {
      padding: 16px 20px;
      border-bottom: 1px solid #3e3e42;
    }
    header h2 {
      margin: 0 0 6px;
      font-size: 18px;
      font-weight: 600;
    }
    header p {
      margin: 4px 0;
      color: #9da5b4;
      font-size: 12px;
    }
    main {
      flex: 1;
      display: flex;
      flex-direction: column;
      padding: 16px 20px;
      gap: 12px;
      overflow: hidden;
    }
    textarea {
      flex: 1;
      width: 100%;
      resize: none;
      font-family: 'Consolas', 'Courier New', monospace;
      font-size: 13px;
      background: #252526;
      color: #edeef0;
      border: 1px solid #3e3e42;
      border-radius: 6px;
      padding: 12px 14px;
      box-sizing: border-box;
      line-height: 1.5;
    }
    footer {
      padding: 12px 20px 16px;
      border-top: 1px solid #3e3e42;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    button {
      padding: 10px 20px;
      border-radius: 4px;
      border: none;
      font-weight: 600;
      cursor: pointer;
      color: white;
      background: #0e639c;
    }
    button:hover {
      background: #1177bb;
    }
    button:disabled {
      background: #3a3d41;
      cursor: default;
    }
    .empty-state {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      color: #8a8f98;
      font-size: 14px;
      border: 1px dashed #3e3e42;
      border-radius: 6px;
      background: #252526;
    }
  </style>
</head>
<body>
  <header>
    <h2>DocCo Plan Editor</h2>
    <p>${goal ? `🎯 목표: ${goal}` : "Plan을 생성하면 여기에서 편집할 수 있습니다."}</p>
    ${generatedAt ? `<p>🕒 생성 시각: ${generatedAt}</p>` : ""}
  </header>
  <main>
    ${hasPlan
      ? `<textarea id="plan-editor" spellcheck="false">${markdown.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</textarea>`
      : `<div class="empty-state">Plan 데이터가 없습니다. DocCo 패널에서 /plan 명령으로 생성해주세요.</div>`
    }
  </main>
  <footer>
    <div>
      <div>${token ? `토큰: ${token}` : "Plan 토큰 없음"}</div>
      <div id="plan-status" class="status-label">${lastSummary}</div>
    </div>
    <button id="run-button" ${hasPlan && token ? "" : "disabled"}>Run Plan</button>
  </footer>

  <script nonce="${nonce}">
    (function() {
      const vscode = acquireVsCodeApi();
      const button = document.getElementById('run-button');
      const status = document.getElementById('plan-status');
      if (!button) {
        return;
      }
      button.addEventListener('click', () => {
        const editor = document.getElementById('plan-editor');
        const markdown = editor ? editor.value : '';
        const token = '${token.replace(/'/g, "\'")}';
        button.disabled = true;
        button.textContent = 'Running...';
        if (status) {
          status.textContent = '실행 중...';
        }
        vscode.postMessage({
          type: 'run-plan',
          markdown,
          token,
        });
      });

      window.addEventListener('message', (event) => {
        const data = event.data;
        if (!data || typeof data !== 'object') {
          return;
        }
        if (data.type === 'run-plan-result') {
          button.disabled = false;
          button.textContent = 'Run Plan';
          if (status) {
            status.textContent = data.message || '';
          }
        }
        if (data.type === 'plan-task-results-summary' && status) {
          status.textContent = data.message || '';
        }
      });
    })();
  </script>
</body>
</html>`;
  }

  private dispose(): void {
    PlanPanel.instance = undefined;
    while (this.disposables.length) {
      const disposable = this.disposables.pop();
      disposable?.dispose();
    }
  }
}
