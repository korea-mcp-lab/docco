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
    .plan-container {
      flex: 1;
      display: flex;
      flex-direction: column;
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
      display: none;
    }
    .markdown-view {
      flex: 1;
      overflow-y: auto;
      padding: 12px 14px;
      background: #252526;
      border: 1px solid #3e3e42;
      border-radius: 6px;
      font-size: 13px;
      line-height: 1.6;
      color: #d4d4d4;
    }
    .markdown-view h1 {
      font-size: 24px;
      font-weight: 600;
      margin: 16px 0 12px;
      color: #ffffff;
      border-bottom: 1px solid #3e3e42;
      padding-bottom: 8px;
    }
    .markdown-view h2 {
      font-size: 20px;
      font-weight: 600;
      margin: 20px 0 12px;
      color: #ffffff;
      border-bottom: 1px solid #3e3e42;
      padding-bottom: 6px;
    }
    .markdown-view h3 {
      font-size: 16px;
      font-weight: 600;
      margin: 16px 0 8px;
      color: #d4d4d4;
    }
    .markdown-view h4, .markdown-view h5, .markdown-view h6 {
      font-size: 14px;
      font-weight: 600;
      margin: 12px 0 6px;
      color: #d4d4d4;
    }
    .markdown-view p {
      margin: 8px 0;
      color: #d4d4d4;
    }
    .markdown-view ul, .markdown-view ol {
      margin: 8px 0;
      padding-left: 24px;
      color: #d4d4d4;
    }
    .markdown-view li {
      margin: 4px 0;
      color: #d4d4d4;
    }
    .markdown-view code {
      background: #1e1e1e;
      color: #d7ba7d;
      padding: 2px 6px;
      border-radius: 3px;
      font-family: 'Consolas', 'Courier New', monospace;
      font-size: 12px;
    }
    .markdown-view pre {
      background: #1e1e1e;
      border: 1px solid #3e3e42;
      border-radius: 4px;
      padding: 12px;
      overflow-x: auto;
      margin: 12px 0;
    }
    .markdown-view pre code {
      background: transparent;
      padding: 0;
      color: #d4d4d4;
    }
    .markdown-view strong {
      font-weight: 600;
      color: #ffffff;
    }
    .markdown-view em {
      font-style: italic;
    }
    .markdown-view blockquote {
      border-left: 3px solid #0e639c;
      padding-left: 12px;
      margin: 12px 0;
      color: #9da5b4;
    }
    .markdown-view hr {
      border: none;
      border-top: 1px solid #3e3e42;
      margin: 16px 0;
    }
    .edit-toggle {
      position: absolute;
      top: 16px;
      right: 20px;
      padding: 6px 12px;
      font-size: 12px;
      background: #3e3e42;
      color: #d4d4d4;
      border: 1px solid #3e3e42;
      border-radius: 4px;
      cursor: pointer;
    }
    .edit-toggle:hover {
      background: #464647;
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
      ? `<div class="plan-container">
          <button class="edit-toggle" id="edit-toggle">편집</button>
          <textarea id="plan-editor" spellcheck="false">${this.escapeHtml(markdown)}</textarea>
          <div class="markdown-view" id="markdown-view">${this.renderMarkdown(markdown)}</div>
        </div>`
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
      const editToggle = document.getElementById('edit-toggle');
      const editor = document.getElementById('plan-editor');
      const markdownView = document.getElementById('markdown-view');
      let isEditMode = false;

      function processInlineMarkdown(text) {
        // 인라인 마크다운 처리 (볼드, 이탤릭)
        let result = text;
        // 볼드 처리 (이중 별표)
        result = result.replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>');
        // 이탤릭 처리 (단일 별표, 볼드가 아닌 경우)
        result = result.replace(/(?<!\\*)\\*([^*\\n]+?)\\*(?!\\*)/g, '<em>$1</em>');
        return result;
      }

      function renderMarkdown(markdown) {
        // 1. 코드 블록을 먼저 추출하고 임시 플레이스홀더로 교체
        const codeBlocks = [];
        let html = markdown.replace(/\`\`\`([\\s\\S]*?)\`\`\`/g, function(match, code) {
          const placeholder = '__CODE_BLOCK_' + codeBlocks.length + '__';
          codeBlocks.push(code);
          return placeholder;
        });
        
        // 인라인 코드도 임시 플레이스홀더로 교체
        const inlineCodes = [];
        html = html.replace(/\`([^\`\\n]+)\`/g, function(match, code) {
          const placeholder = '__INLINE_CODE_' + inlineCodes.length + '__';
          inlineCodes.push(code);
          return placeholder;
        });
        
        // HTML 이스케이프
        html = html
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;");
        
        // 2. 헤더 처리
        html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
        html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
        html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');
        
        // 3. 리스트 처리 (라인별로 처리하여 더 정확하게)
        const lines = html.split('\\n');
        const processedLines = [];
        let inList = false;
        let listItems = [];
        
        for (let i = 0; i < lines.length; i++) {
          const line = lines[i];
          const trimmed = line.trim();
          
          // 체크박스 리스트 항목
          if (/^\\- \\[ \\] (.+)$/.test(trimmed)) {
            if (!inList) {
              inList = true;
              listItems = [];
            }
            const content = trimmed.replace(/^\\- \\[ \\] (.+)$/, '$1');
            listItems.push('<li style="list-style: none;"><input type="checkbox" disabled> ' + processInlineMarkdown(content) + '</li>');
            continue;
          }
          if (/^\\- \\[[xX]\\] (.+)$/.test(trimmed)) {
            if (!inList) {
              inList = true;
              listItems = [];
            }
            const content = trimmed.replace(/^\\- \\[[xX]\\] (.+)$/, '$1');
            listItems.push('<li style="list-style: none;"><input type="checkbox" checked disabled> ' + processInlineMarkdown(content) + '</li>');
            continue;
          }
          
          // 일반 리스트 항목
          if (/^\\- (.+)$/.test(trimmed)) {
            if (!inList) {
              inList = true;
              listItems = [];
            }
            const content = trimmed.replace(/^\\- (.+)$/, '$1');
            listItems.push('<li>' + processInlineMarkdown(content) + '</li>');
            continue;
          }
          
          // 리스트가 끝남
          if (inList && trimmed && !trimmed.match(/^\\-/)) {
            processedLines.push('<ul>' + listItems.join('') + '</ul>');
            listItems = [];
            inList = false;
          }
          
          // 리스트가 아닌 줄
          if (!inList) {
            processedLines.push(line);
          }
        }
        
        // 마지막 리스트 처리
        if (inList && listItems.length > 0) {
          processedLines.push('<ul>' + listItems.join('') + '</ul>');
        }
        
        html = processedLines.join('\\n');
        
        // 4. 인라인 코드 복원
        inlineCodes.forEach(function(code, index) {
          const escapedCode = code
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
          html = html.replace('__INLINE_CODE_' + index + '__', '<code>' + escapedCode + '</code>');
        });
        
        // 5. 코드 블록 복원
        codeBlocks.forEach(function(code, index) {
          const escapedCode = code
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");
          html = html.replace('__CODE_BLOCK_' + index + '__', '<pre><code>' + escapedCode + '</code></pre>');
        });
        
        // 6. Paragraphs
        html = html.split('\\n').map(function(line) {
          const trimmed = line.trim();
          if (!trimmed || trimmed.startsWith('<') || trimmed.startsWith('</')) {
            return line;
          }
          if (!trimmed.match(/^<[hul]/) && !trimmed.match(/^<pre>/) && !trimmed.match(/^__CODE_BLOCK_/)) {
            return '<p>' + line + '</p>';
          }
          return line;
        }).join('\\n');
        
        // 7. 정리
        html = html.replace(/<p>\\s*<\\/p>/g, '');
        html = html.replace(/<p>(<[hul])/g, '$1');
        html = html.replace(/(<\\/[hul]>)\\s*<\\/p>/g, '$1');
        html = html.replace(/<p>(<pre>)/g, '$1');
        html = html.replace(/(<\\/pre>)\\s*<\\/p>/g, '$1');
        
        return html;
      }

      function updateMarkdownView() {
        if (editor && markdownView) {
          const markdown = editor.value;
          markdownView.innerHTML = renderMarkdown(markdown);
        }
      }

      if (editToggle && editor && markdownView) {
        editToggle.addEventListener('click', () => {
          isEditMode = !isEditMode;
          if (isEditMode) {
            editor.style.display = 'block';
            markdownView.style.display = 'none';
            editToggle.textContent = '보기';
            editor.focus();
          } else {
            editor.style.display = 'none';
            markdownView.style.display = 'block';
            editToggle.textContent = '편집';
            updateMarkdownView();
          }
        });
      }

      if (editor) {
        editor.addEventListener('input', () => {
          if (!isEditMode) {
            updateMarkdownView();
          }
        });
      }

      if (!button) {
        return;
      }
      button.addEventListener('click', () => {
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

  private escapeHtml(text: string): string {
    return text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  private renderMarkdown(markdown: string): string {
    // 1. 코드 블록을 먼저 추출하고 임시 플레이스홀더로 교체 (코드 블록 내부 마크다운 파싱 방지)
    const codeBlocks: string[] = [];
    let html = markdown.replace(/```([\s\S]*?)```/g, (match, code) => {
      const placeholder = `__CODE_BLOCK_${codeBlocks.length}__`;
      codeBlocks.push(code);
      return placeholder;
    });
    
    // 인라인 코드도 임시 플레이스홀더로 교체
    const inlineCodes: string[] = [];
    html = html.replace(/`([^`\n]+)`/g, (match, code) => {
      const placeholder = `__INLINE_CODE_${inlineCodes.length}__`;
      inlineCodes.push(code);
      return placeholder;
    });
    
    // HTML 이스케이프 (코드 블록 및 인라인 코드 제외)
    html = this.escapeHtml(html);
    
    // 2. 헤더 처리 (코드 블록 이후)
    html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
    html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
    html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');
    
    // 3. 리스트 처리 (라인별로 처리하여 더 정확하게)
    const lines = html.split('\n');
    const processedLines: string[] = [];
    let inList = false;
    let listItems: string[] = [];
    
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line === undefined) {
        continue;
      }
      const trimmed = line.trim();
      
      // 체크박스 리스트 항목
      if (/^\- \[ \] (.+)$/.test(trimmed)) {
        if (!inList) {
          inList = true;
          listItems = [];
        }
        const content = trimmed.replace(/^\- \[ \] (.+)$/, '$1');
        listItems.push(`<li style="list-style: none;"><input type="checkbox" disabled> ${this.processInlineMarkdown(content)}</li>`);
        continue;
      }
      if (/^\- \[[xX]\] (.+)$/.test(trimmed)) {
        if (!inList) {
          inList = true;
          listItems = [];
        }
        const content = trimmed.replace(/^\- \[[xX]\] (.+)$/, '$1');
        listItems.push(`<li style="list-style: none;"><input type="checkbox" checked disabled> ${this.processInlineMarkdown(content)}</li>`);
        continue;
      }
      
      // 일반 리스트 항목
      if (/^\- (.+)$/.test(trimmed)) {
        if (!inList) {
          inList = true;
          listItems = [];
        }
        const content = trimmed.replace(/^\- (.+)$/, '$1');
        listItems.push(`<li>${this.processInlineMarkdown(content)}</li>`);
        continue;
      }
      
      // 리스트가 끝남
      if (inList && trimmed && !trimmed.match(/^\-/)) {
        processedLines.push(`<ul>${listItems.join('')}</ul>`);
        listItems = [];
        inList = false;
      }
      
      // 리스트가 아닌 줄
      if (!inList) {
        processedLines.push(line);
      }
    }
    
    // 마지막 리스트 처리
    if (inList && listItems.length > 0) {
      processedLines.push(`<ul>${listItems.join('')}</ul>`);
    }
    
    html = processedLines.join('\n');
    
    // 4. 인라인 코드 복원
    inlineCodes.forEach((code, index) => {
      const escapedCode = this.escapeHtml(code);
      html = html.replace(`__INLINE_CODE_${index}__`, `<code>${escapedCode}</code>`);
    });
    
    // 5. 코드 블록 복원
    codeBlocks.forEach((code, index) => {
      const escapedCode = this.escapeHtml(code);
      html = html.replace(`__CODE_BLOCK_${index}__`, `<pre><code>${escapedCode}</code></pre>`);
    });
    
    // 6. Paragraphs (헤더, 리스트, 코드 블록이 아닌 줄)
    html = html.split('\n').map(line => {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('<') || trimmed.startsWith('</')) {
        return line;
      }
      // 헤더, 리스트, 코드 블록이 아닌 경우에만 <p> 태그 추가
      if (!trimmed.match(/^<[hul]/) && !trimmed.match(/^<pre>/) && !trimmed.match(/^__CODE_BLOCK_/)) {
        return `<p>${line}</p>`;
      }
      return line;
    }).join('\n');
    
    // 7. 정리: 빈 paragraph 제거, 헤더/리스트 앞뒤 paragraph 제거
    html = html.replace(/<p>\s*<\/p>/g, '');
    html = html.replace(/<p>(<[hul])/g, '$1');
    html = html.replace(/(<\/[hul]>)\s*<\/p>/g, '$1');
    html = html.replace(/<p>(<pre>)/g, '$1');
    html = html.replace(/(<\/pre>)\s*<\/p>/g, '$1');
    
    return html;
  }

  private processInlineMarkdown(text: string): string {
    // 인라인 마크다운 처리 (볼드, 이탤릭)
    // 인라인 코드는 이미 플레이스홀더로 교체되었으므로 여기서는 처리하지 않음
    let result = text;
    
    // 볼드 처리 (이중 별표)
    result = result.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    
    // 이탤릭 처리 (단일 별표, 볼드가 아닌 경우)
    result = result.replace(/(?<!\*)\*([^*\n]+?)\*(?!\*)/g, '<em>$1</em>');
    
    return result;
  }


  private dispose(): void {
    PlanPanel.instance = undefined;
    while (this.disposables.length) {
      const disposable = this.disposables.pop();
      disposable?.dispose();
    }
  }
}
