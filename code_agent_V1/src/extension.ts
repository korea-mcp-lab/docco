import * as vscode from "vscode";
import * as path from "path";
import { LangGraphSession } from "./langraphSession";
import { PlanPanel, PlanRunPayload } from "./planPanel";
import type {
  ChatResult,
  TaskResult,
  FileChange,
  FileDiffHunk,
} from "./langraphClient";

// Diff 상태 관리 클래스
class FileDiffState {
  public readonly filePath: string;
  public readonly oldContent: string;
  public readonly newContent: string;
  public readonly diff: FileDiffHunk[];
  public readonly uri: vscode.Uri;
  private editor: vscode.TextEditor | undefined;
  private removedDecoration: vscode.TextEditorDecorationType;
  private addedDecoration: vscode.TextEditorDecorationType;
  private isApplied: boolean = false;
  private currentHunkIndex: number = 0; // 현재 선택된 hunk 인덱스
  private documentChangeListener: vscode.Disposable | undefined;

  constructor(
    filePath: string,
    oldContent: string,
    newContent: string,
    diff: FileDiffHunk[],
    uri: vscode.Uri
  ) {
    this.filePath = filePath;
    this.oldContent = oldContent;
    this.newContent = newContent;
    this.diff = diff;
    this.uri = uri;

    // 삭제 라인 decoration (빨간색 배경 + 취소선) - Cursor 스타일
    this.removedDecoration = vscode.window.createTextEditorDecorationType({
      backgroundColor: new vscode.ThemeColor(
        "diffEditor.removedTextBackground"
      ),
      textDecoration: "line-through",
      color: new vscode.ThemeColor("diffEditor.removedTextForeground"),
      isWholeLine: true, // 전체 라인에 배경색 적용
      overviewRulerColor: new vscode.ThemeColor(
        "diffEditor.removedTextBackground"
      ),
      overviewRulerLane: vscode.OverviewRulerLane.Left,
    });

    // 추가 라인 decoration (초록색 배경) - Cursor 스타일
    this.addedDecoration = vscode.window.createTextEditorDecorationType({
      backgroundColor: new vscode.ThemeColor(
        "diffEditor.insertedTextBackground"
      ),
      color: new vscode.ThemeColor("diffEditor.insertedTextForeground"),
      isWholeLine: true, // 전체 라인에 배경색 적용
      overviewRulerColor: new vscode.ThemeColor(
        "diffEditor.insertedTextBackground"
      ),
      overviewRulerLane: vscode.OverviewRulerLane.Right,
    });
  }

  async setEditor(editor: vscode.TextEditor): Promise<void> {
    this.editor = editor;

    // 기존 리스너가 있으면 제거
    if (this.documentChangeListener) {
      this.documentChangeListener.dispose();
    }

    // 최종 코드만 표시 (diff decoration 제거)
    const currentContent = editor.document.getText();
    if (currentContent !== this.newContent) {
      const edit = new vscode.WorkspaceEdit();
      const fullRange = new vscode.Range(
        editor.document.positionAt(0),
        editor.document.positionAt(currentContent.length)
      );
      edit.replace(this.uri, fullRange, this.newContent);
      await vscode.workspace.applyEdit(edit);
    }
  }

  private clearDecorations(): void {
    // Diff decoration 제거 - 더 이상 사용하지 않음
    if (this.editor) {
      this.editor.setDecorations(this.removedDecoration, []);
      this.editor.setDecorations(this.addedDecoration, []);
    }
  }

  private applyDecorations(): void {
    // Diff decoration 적용 - 더 이상 사용하지 않음
    // 빈 함수로 유지 (호출되는 곳이 있을 수 있음)
  }

  private async insertAddedLinesTemporarily(): Promise<void> {
    // Diff decoration 제거로 인해 더 이상 사용하지 않음
    // 빈 함수로 유지 (호출되는 곳이 있을 수 있음)
  }

  async accept(): Promise<void> {
    if (this.isApplied) {
      return;
    }

    // new_content로 변환: 삭제된 라인을 제거하고 추가된 라인만 남김
    if (!this.editor) {
      // 에디터가 열려있지 않으면 파일에 직접 쓰기
      await vscode.workspace.fs.writeFile(
        this.uri,
        Buffer.from(this.newContent, "utf8")
      );
    } else {
      // 에디터가 열려있으면 TextEditorEdit 사용
      // 현재 문서에서 삭제된 라인을 제거하고 추가된 라인만 남김
      const edit = new vscode.WorkspaceEdit();
      const fullRange = new vscode.Range(
        this.editor.document.positionAt(0),
        this.editor.document.positionAt(this.editor.document.getText().length)
      );
      edit.replace(this.uri, fullRange, this.newContent);
      await vscode.workspace.applyEdit(edit);
    }

    this.isApplied = true;
    this.clearDecorations();
  }

  async undo(): Promise<void> {
    // old_content로 복원
    if (!this.editor) {
      // 에디터가 열려있지 않으면 파일에 직접 쓰기
      await vscode.workspace.fs.writeFile(
        this.uri,
        Buffer.from(this.oldContent, "utf8")
      );
    } else {
      // 에디터가 열려있으면 TextEditorEdit 사용
      const edit = new vscode.WorkspaceEdit();
      const fullRange = new vscode.Range(
        this.editor.document.positionAt(0),
        this.editor.document.positionAt(this.editor.document.getText().length)
      );
      edit.replace(this.uri, fullRange, this.oldContent);
      await vscode.workspace.applyEdit(edit);
    }
    this.isApplied = false;
  }

  getCurrentHunkIndex(): number {
    return this.currentHunkIndex;
  }

  getTotalHunks(): number {
    return this.diff.length;
  }

  navigateToHunk(index: number): void {
    if (index >= 0 && index < this.diff.length) {
      this.currentHunkIndex = index;
      this.scrollToHunk();
    }
  }

  navigateNext(): void {
    if (this.currentHunkIndex < this.diff.length - 1) {
      this.currentHunkIndex++;
      this.scrollToHunk();
    }
  }

  navigatePrev(): void {
    if (this.currentHunkIndex > 0) {
      this.currentHunkIndex--;
      this.scrollToHunk();
    }
  }

  private scrollToHunk(): void {
    if (!this.editor || this.diff.length === 0) {
      return;
    }

    const hunk = this.diff[this.currentHunkIndex];
    if (!hunk) {
      return;
    }

    const document = this.editor.document;
    const hunkStartOld = hunk.old_start - 1; // 0-based

    if (hunkStartOld >= 0 && hunkStartOld < document.lineCount) {
      try {
        const range = document.lineAt(hunkStartOld).range;
        this.editor.revealRange(range, vscode.TextEditorRevealType.InCenter);
        this.editor.selection = new vscode.Selection(range.start, range.start);
      } catch {
        // 무시
      }
    }
  }

  dispose(): void {
    this.clearDecorations();
    if (this.documentChangeListener) {
      this.documentChangeListener.dispose();
      this.documentChangeListener = undefined;
    }
    this.removedDecoration.dispose();
    this.addedDecoration.dispose();
  }
}

// Diff 상태 관리자
class DiffStateManager {
  private states = new Map<string, FileDiffState>();
  private navigationPrevStatusBar: vscode.StatusBarItem;
  private navigationInfoStatusBar: vscode.StatusBarItem;
  private navigationNextStatusBar: vscode.StatusBarItem;
  private undoStatusBar: vscode.StatusBarItem;
  private keepStatusBar: vscode.StatusBarItem;
  private undoAllStatusBar: vscode.StatusBarItem;
  private keepAllStatusBar: vscode.StatusBarItem;
  private activeState: FileDiffState | undefined;

  constructor() {
    // 네비게이션 이전 버튼 (높은 priority로 왼쪽에 먼저 표시)
    this.navigationPrevStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      200
    );
    this.navigationPrevStatusBar.command = "docco.navigateDiffPrev";
    this.navigationPrevStatusBar.tooltip = "이전 diff로 이동";

    // 네비게이션 정보 (1/15)
    this.navigationInfoStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      199
    );
    this.navigationInfoStatusBar.tooltip = "현재 diff 위치";

    // 네비게이션 다음 버튼
    this.navigationNextStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      198
    );
    this.navigationNextStatusBar.command = "docco.navigateDiffNext";
    this.navigationNextStatusBar.tooltip = "다음 diff로 이동";

    // Undo StatusBar
    this.undoStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      197
    );
    this.undoStatusBar.command = "docco.undoChange";
    this.undoStatusBar.tooltip = "변경사항 되돌리기 (Ctrl+N)";

    // Keep StatusBar
    this.keepStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      196
    );
    this.keepStatusBar.command = "docco.acceptChange";
    this.keepStatusBar.tooltip = "변경사항 적용 (Ctrl+Shift+Y)";

    // Undo All StatusBar
    this.undoAllStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      195
    );
    this.undoAllStatusBar.command = "docco.undoAllChanges";
    this.undoAllStatusBar.tooltip = "모든 변경사항 되돌리기";

    // Keep All StatusBar
    this.keepAllStatusBar = vscode.window.createStatusBarItem(
      vscode.StatusBarAlignment.Left,
      194
    );
    this.keepAllStatusBar.command = "docco.acceptAllChanges";
    this.keepAllStatusBar.tooltip = "모든 변경사항 적용";

    this.updateStatusBar();
  }

  addState(state: FileDiffState): void {
    this.states.set(state.uri.toString(), state);
    // 활성 에디터가 해당 파일이면 activeState로 설정
    const activeEditor = vscode.window.activeTextEditor;
    if (
      activeEditor &&
      activeEditor.document.uri.toString() === state.uri.toString()
    ) {
      this.activeState = state;
    } else if (!this.activeState) {
      // activeState가 없으면 새로 추가된 state를 activeState로 설정
      this.activeState = state;
    }
    this.updateStatusBar();
  }

  getState(uri: vscode.Uri): FileDiffState | undefined {
    return this.states.get(uri.toString());
  }

  getAllStates(): FileDiffState[] {
    return Array.from(this.states.values());
  }

  removeState(uri: vscode.Uri): void {
    const state = this.states.get(uri.toString());
    if (state) {
      state.dispose();
      this.states.delete(uri.toString());
      if (this.activeState === state) {
        this.activeState = undefined;
      }
      this.updateStatusBar();
    }
  }

  setActiveState(state: FileDiffState | undefined): void {
    this.activeState = state;
    this.updateStatusBar();
  }

  getActiveState(): FileDiffState | undefined {
    return this.activeState;
  }

  private updateStatusBar(): void {
    const hasStates = this.states.size > 0;
    const state = this.activeState;

    if (hasStates) {
      // activeState가 없으면 첫 번째 state를 activeState로 설정
      if (!state && this.states.size > 0) {
        const firstState = Array.from(this.states.values())[0];
        this.activeState = firstState;
        this.updateStatusBar();
        return;
      }

      if (state) {
        const currentIndex = state.getCurrentHunkIndex() + 1; // 1-based
        const totalHunks = state.getTotalHunks();

        // 네비게이션 StatusBar 업데이트 (사진 형식: < 1/1 >)
        if (totalHunks > 0) {
          this.navigationPrevStatusBar.text = "<";
          this.navigationPrevStatusBar.show();
          this.navigationInfoStatusBar.text = ` ${currentIndex}/${totalHunks} `;
          this.navigationInfoStatusBar.show();
          this.navigationNextStatusBar.text = ">";
          this.navigationNextStatusBar.show();
        } else {
          // diff가 없어도 네비게이션은 숨기고 버튼만 표시
          this.navigationPrevStatusBar.hide();
          this.navigationInfoStatusBar.hide();
          this.navigationNextStatusBar.hide();
        }

        // Undo StatusBar
        this.undoStatusBar.text = "Undo Ctrl+N";
        this.undoStatusBar.show();

        // Keep StatusBar (사진 형식: ✓ Keep Ctrl+Shift+Y)
        this.keepStatusBar.text = "✓ Keep Ctrl+Shift+Y";
        this.keepStatusBar.show();

        // Undo All StatusBar
        if (this.states.size > 1) {
          this.undoAllStatusBar.text = "Undo All";
          this.undoAllStatusBar.show();
        } else {
          this.undoAllStatusBar.hide();
        }

        // Keep All StatusBar
        if (this.states.size > 1) {
          this.keepAllStatusBar.text = "Keep All";
          this.keepAllStatusBar.show();
        } else {
          this.keepAllStatusBar.hide();
        }
      } else {
        // activeState가 없지만 states가 있는 경우 (이론적으로 발생하지 않아야 함)
        this.navigationPrevStatusBar.hide();
        this.navigationInfoStatusBar.hide();
        this.navigationNextStatusBar.hide();
        this.undoStatusBar.hide();
        this.keepStatusBar.hide();
        this.undoAllStatusBar.hide();
        this.keepAllStatusBar.hide();
      }
    } else {
      // 모든 StatusBar 숨기기
      this.navigationPrevStatusBar.hide();
      this.navigationInfoStatusBar.hide();
      this.navigationNextStatusBar.hide();
      this.undoStatusBar.hide();
      this.keepStatusBar.hide();
      this.undoAllStatusBar.hide();
      this.keepAllStatusBar.hide();
    }
  }

  dispose(): void {
    for (const state of this.states.values()) {
      state.dispose();
    }
    this.states.clear();
    this.navigationPrevStatusBar.dispose();
    this.navigationInfoStatusBar.dispose();
    this.navigationNextStatusBar.dispose();
    this.undoStatusBar.dispose();
    this.keepStatusBar.dispose();
    this.undoAllStatusBar.dispose();
    this.keepAllStatusBar.dispose();
  }
}

const diffStateManager = new DiffStateManager();

export function activate(context: vscode.ExtensionContext) {
  // Chat panel 커맨드
  const chatPanelDisposable = vscode.commands.registerCommand(
    "docco.chatPanel",
    () => openChatPanel(context)
  );
  context.subscriptions.push(chatPanelDisposable);

  // Accept Change 커맨드
  const acceptChangeDisposable = vscode.commands.registerCommand(
    "docco.acceptChange",
    async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showWarningMessage("활성 에디터가 없습니다.");
        return;
      }

      const state = diffStateManager.getState(editor.document.uri);
      if (!state) {
        vscode.window.showWarningMessage("이 파일에 대한 변경사항이 없습니다.");
        return;
      }

      await state.accept();
      vscode.window.showInformationMessage(
        `✅ ${path.basename(state.filePath)} 변경사항을 적용했습니다.`
      );
      diffStateManager.removeState(editor.document.uri);
    }
  );
  context.subscriptions.push(acceptChangeDisposable);

  // Undo Change 커맨드
  const undoChangeDisposable = vscode.commands.registerCommand(
    "docco.undoChange",
    async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        vscode.window.showWarningMessage("활성 에디터가 없습니다.");
        return;
      }

      const state = diffStateManager.getState(editor.document.uri);
      if (!state) {
        vscode.window.showWarningMessage("이 파일에 대한 변경사항이 없습니다.");
        return;
      }

      await state.undo();
      vscode.window.showInformationMessage(
        `↶ ${path.basename(state.filePath)} 변경사항을 되돌렸습니다.`
      );
    }
  );
  context.subscriptions.push(undoChangeDisposable);

  // Accept All Changes 커맨드
  const acceptAllDisposable = vscode.commands.registerCommand(
    "docco.acceptAllChanges",
    async () => {
      const states = diffStateManager.getAllStates();
      if (states.length === 0) {
        vscode.window.showInformationMessage("적용할 변경사항이 없습니다.");
        return;
      }

      const result = await vscode.window.showWarningMessage(
        `${states.length}개 파일의 변경사항을 모두 적용하시겠습니까?`,
        { modal: true },
        "적용",
        "취소"
      );

      if (result === "적용") {
        for (const state of states) {
          await state.accept();
        }
        vscode.window.showInformationMessage(
          `✅ ${states.length}개 파일의 변경사항을 모두 적용했습니다.`
        );
        // 모든 상태 제거
        for (const state of states) {
          diffStateManager.removeState(state.uri);
        }
      }
    }
  );
  context.subscriptions.push(acceptAllDisposable);

  // Show Diff Actions 커맨드 (StatusBar 클릭 시)
  const showDiffActionsDisposable = vscode.commands.registerCommand(
    "docco.showDiffActions",
    async () => {
      const states = diffStateManager.getAllStates();
      if (states.length === 0) {
        vscode.window.showInformationMessage("변경사항이 없습니다.");
        return;
      }

      const items = states.map((state) => ({
        label: path.basename(state.filePath),
        description: state.filePath,
        state: state,
      }));

      const selected = await vscode.window.showQuickPick(items, {
        placeHolder: "변경사항을 확인할 파일을 선택하세요",
      });

      if (selected) {
        const uri = selected.state.uri;
        await vscode.window.showTextDocument(uri);
      }
    }
  );
  context.subscriptions.push(showDiffActionsDisposable);

  // Navigate Diff Next 커맨드
  const navigateDiffNextDisposable = vscode.commands.registerCommand(
    "docco.navigateDiffNext",
    () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        return;
      }

      const state = diffStateManager.getState(editor.document.uri);
      if (state) {
        state.navigateNext();
        diffStateManager.setActiveState(state);
      }
    }
  );
  context.subscriptions.push(navigateDiffNextDisposable);

  // Navigate Diff Prev 커맨드
  const navigateDiffPrevDisposable = vscode.commands.registerCommand(
    "docco.navigateDiffPrev",
    () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) {
        return;
      }

      const state = diffStateManager.getState(editor.document.uri);
      if (state) {
        state.navigatePrev();
        diffStateManager.setActiveState(state);
      }
    }
  );
  context.subscriptions.push(navigateDiffPrevDisposable);

  // Undo All Changes 커맨드
  const undoAllDisposable = vscode.commands.registerCommand(
    "docco.undoAllChanges",
    async () => {
      const states = diffStateManager.getAllStates();
      if (states.length === 0) {
        vscode.window.showInformationMessage("되돌릴 변경사항이 없습니다.");
        return;
      }

      const result = await vscode.window.showWarningMessage(
        `${states.length}개 파일의 변경사항을 모두 되돌리시겠습니까?`,
        { modal: true },
        "되돌리기",
        "취소"
      );

      if (result === "되돌리기") {
        for (const state of states) {
          await state.undo();
        }
        vscode.window.showInformationMessage(
          `↶ ${states.length}개 파일의 변경사항을 모두 되돌렸습니다.`
        );
      }
    }
  );
  context.subscriptions.push(undoAllDisposable);

  // 에디터가 열릴 때 diff 상태 연결
  const onDidChangeActiveTextEditorDisposable =
    vscode.window.onDidChangeActiveTextEditor(async (editor) => {
      if (editor) {
        const state = diffStateManager.getState(editor.document.uri);
        if (state) {
          await state.setEditor(editor);
          diffStateManager.setActiveState(state);
        } else {
          diffStateManager.setActiveState(undefined);
        }
      } else {
        diffStateManager.setActiveState(undefined);
      }
    });
  context.subscriptions.push(onDidChangeActiveTextEditorDisposable);

  // 문서가 저장될 때 diff 상태 제거
  const onDidSaveTextDocumentDisposable =
    vscode.workspace.onDidSaveTextDocument((document) => {
      const state = diffStateManager.getState(document.uri);
      if (state) {
        diffStateManager.removeState(document.uri);
      }
    });
  context.subscriptions.push(onDidSaveTextDocumentDisposable);

  // Extension이 비활성화될 때 정리
  context.subscriptions.push({
    dispose: () => {
      diffStateManager.dispose();
    },
  });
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
      // postBot("▶️ Plan 실행을 시작합니다...");

      await vscode.workspace.fs.createDirectory(docsDir);
      const contents = payload.markdown.endsWith("\n")
        ? payload.markdown
        : `${payload.markdown}\n`;
      await vscode.workspace.fs.writeFile(
        planUri,
        Buffer.from(contents, "utf8")
      );
      // postBot("💾 최신 Plan.md를 저장했습니다.");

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
      // 각 메시지를 개별적으로 즉시 표시 (배치 처리 제거)
      for (const entry of result.progressLog) {
        if (entry?.trim()) {
          const trimmedEntry = entry.trim();
          postBot(trimmedEntry);

          // Notification에 진행 상황 표시
          if (trimmedEntry.includes("Phase") || trimmedEntry.includes("Task")) {
            // 진행 중인 작업
            if (
              trimmedEntry.includes("진행 중") ||
              trimmedEntry.includes("⏳")
            ) {
              vscode.window.setStatusBarMessage(`DocCo: ${trimmedEntry}`, 3000);
            }
            // 완료된 작업
            else if (
              trimmedEntry.includes("완료") ||
              trimmedEntry.includes("✅")
            ) {
              vscode.window.showInformationMessage(`DocCo: ${trimmedEntry}`, {
                modal: false,
              });
            }
            // 실패한 작업
            else if (
              trimmedEntry.includes("실패") ||
              trimmedEntry.includes("❌")
            ) {
              vscode.window.showWarningMessage(`DocCo: ${trimmedEntry}`, {
                modal: false,
              });
            }
          }
        }
      }
    }

    if (result.planPreview) {
      PlanPanel.show(context, result.planPreview, executePlanRunFromPanel);
    }

    // Task 결과가 있으면 먼저 처리 (완료 메시지 즉시 표시)
    if (result.taskResults && result.taskResults.length > 0) {
      // Task 결과 처리 (이것이 완료되면 Plan 실행이 완전히 끝남)
      handleTaskResults(result.taskResults);

      // 완료 메시지 표시 후 채팅 패널 포커스 유지
      // 파일이 열려도 채팅 패널이 가려지지 않도록 약간의 지연 후 포커스 복원
      setTimeout(() => {
        panel.reveal(vscode.ViewColumn.Beside, true); // 포커스 유지
      }, 100);
    }

    // output은 taskResults 처리 후에 표시 (서버의 완료 메시지)
    const output = result.output?.trim();
    if (output) {
      postBot(output);
    } else if (!result.planPreview && !result.taskResults) {
      postBot("⚠️ LangGraph에서 비어 있는 응답을 반환했습니다.");
    }

    // 파일 변경사항은 백그라운드로 처리 (메시지 없이)
    if (result.fileChanges && result.fileChanges.length > 0) {
      // 파일 변경사항을 백그라운드로 표시 (메시지 없이)
      // 비동기로 처리하되 완료 메시지 표시에는 영향 없음
      Promise.all(
        result.fileChanges.map((fileChange) =>
          openDiffInEditor(workspaceRoot, fileChange)
        )
      ).then(() => {
        // 파일 열기 후 채팅 패널 포커스 복원
        panel.reveal(vscode.ViewColumn.Beside, true);
      });
    }

    if (result.traceId) {
      vscode.window.setStatusBarMessage(`DocCo Trace: ${result.traceId}`, 5000);
    }
  };

  // 파일 변경 감지를 위한 저장소
  const fileContentSnapshot = new Map<string, string>();

  // Diff 생성 함수 (서버의 generate_diff와 유사한 로직)
  function generateDiff(
    oldContent: string,
    newContent: string
  ): FileDiffHunk[] {
    // None이나 빈 문자열 처리
    const old = oldContent || "";
    const new_ = newContent || "";

    // newContent가 빈 문자열이고 oldContent에 내용이 있는 경우
    // 모든 라인을 removed로 표시 (파일 삭제 케이스)
    if (!new_ && old) {
      const oldLines = old.split(/\r?\n/);
      if (oldLines.length === 0) {
        return [
          {
            old_start: 1,
            old_lines: 1,
            new_start: 1,
            new_lines: 0,
            lines: [
              {
                type: "removed",
                content: old + (old.endsWith("\n") ? "" : "\n"),
              },
            ],
          },
        ];
      } else {
        return [
          {
            old_start: 1,
            old_lines: oldLines.length,
            new_start: 1,
            new_lines: 0,
            lines: oldLines.map((line) => ({
              type: "removed" as const,
              content: line + "\n",
            })),
          },
        ];
      }
    }

    const oldLines = old.split(/\r?\n/);
    const newLines = new_.split(/\r?\n/);

    // 간단한 diff 알고리즘 구현
    const hunks: FileDiffHunk[] = [];
    let i = 0;
    let j = 0;
    let currentHunk: FileDiffHunk | null = null;

    while (i < oldLines.length || j < newLines.length) {
      if (i >= oldLines.length) {
        // 남은 new 라인들 추가
        if (!currentHunk) {
          currentHunk = {
            old_start: i + 1,
            old_lines: 0,
            new_start: j + 1,
            new_lines: 0,
            lines: [],
          };
        }
        currentHunk.lines.push({
          type: "added",
          content: newLines[j] + "\n",
        });
        currentHunk.new_lines++;
        j++;
      } else if (j >= newLines.length) {
        // 남은 old 라인들 제거
        if (!currentHunk) {
          currentHunk = {
            old_start: i + 1,
            old_lines: 0,
            new_start: j + 1,
            new_lines: 0,
            lines: [],
          };
        }
        currentHunk.lines.push({
          type: "removed",
          content: oldLines[i] + "\n",
        });
        currentHunk.old_lines++;
        i++;
      } else if (oldLines[i] === newLines[j]) {
        // 같은 라인 - hunk 종료
        if (currentHunk) {
          hunks.push(currentHunk);
          currentHunk = null;
        }
        i++;
        j++;
      } else {
        // 다른 라인 - 변경 시작
        if (!currentHunk) {
          currentHunk = {
            old_start: i + 1,
            old_lines: 0,
            new_start: j + 1,
            new_lines: 0,
            lines: [],
          };
        }

        // 삭제된 라인인지 확인
        let foundMatch = false;
        for (let k = j + 1; k < newLines.length && k < j + 3; k++) {
          if (oldLines[i] === newLines[k]) {
            // 삭제된 라인
            currentHunk.lines.push({
              type: "removed",
              content: oldLines[i] + "\n",
            });
            currentHunk.old_lines++;
            i++;
            foundMatch = true;
            break;
          }
        }

        if (!foundMatch) {
          // 추가된 라인인지 확인
          for (let k = i + 1; k < oldLines.length && k < i + 3; k++) {
            if (oldLines[k] === newLines[j]) {
              // 추가된 라인
              currentHunk.lines.push({
                type: "added",
                content: newLines[j] + "\n",
              });
              currentHunk.new_lines++;
              j++;
              foundMatch = true;
              break;
            }
          }
        }

        if (!foundMatch) {
          // 교체된 라인 (삭제 + 추가)
          currentHunk.lines.push({
            type: "removed",
            content: oldLines[i] + "\n",
          });
          currentHunk.old_lines++;
          currentHunk.lines.push({
            type: "added",
            content: newLines[j] + "\n",
          });
          currentHunk.new_lines++;
          i++;
          j++;
        }
      }
    }

    // 마지막 hunk 추가
    if (currentHunk) {
      hunks.push(currentHunk);
    }

    // 빈 diff인 경우
    if (hunks.length === 0 && old === new_) {
      return [
        {
          old_start: 1,
          old_lines: oldLines.length,
          new_start: 1,
          new_lines: newLines.length,
          lines: oldLines.map((line) => ({
            type: "unchanged" as const,
            content: line + "\n",
          })),
        },
      ];
    }

    return hunks;
  }

  // 요청 전 파일 내용 저장
  async function saveFileContents(): Promise<void> {
    fileContentSnapshot.clear();
    const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
    if (!workspaceFolder) {
      return;
    }

    // 열려있는 모든 텍스트 문서의 내용 저장
    vscode.workspace.textDocuments.forEach((document) => {
      if (document.uri.scheme === "file") {
        const relativePath = path.relative(
          workspaceFolder.uri.fsPath,
          document.uri.fsPath
        );
        if (!relativePath.startsWith("..") && !path.isAbsolute(relativePath)) {
          fileContentSnapshot.set(relativePath, document.getText());
        }
      }
    });
  }

  // 파일 변경 감지 및 diff 생성
  async function detectAndShowFileChanges(): Promise<void> {
    const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
    if (!workspaceFolder) {
      return;
    }

    // 약간의 지연을 두어 파일 변경이 완전히 반영되도록 함
    await new Promise((resolve) => setTimeout(resolve, 500));

    const changedFiles: Array<{
      filePath: string;
      oldContent: string;
      newContent: string;
      diff: FileDiffHunk[];
    }> = [];

    // 열려있는 모든 텍스트 문서 확인
    vscode.workspace.textDocuments.forEach((document) => {
      if (document.uri.scheme === "file") {
        const relativePath = path.relative(
          workspaceFolder.uri.fsPath,
          document.uri.fsPath
        );
        if (!relativePath.startsWith("..") && !path.isAbsolute(relativePath)) {
          const oldContent = fileContentSnapshot.get(relativePath) || "";
          const newContent = document.getText();

          // 내용이 변경되었는지 확인
          if (oldContent !== newContent) {
            const diff = generateDiff(oldContent, newContent);
            // 변경사항이 있는 hunk만 있는 경우에만 추가
            const hasChanges = diff.some((hunk) =>
              hunk.lines.some(
                (line) => line.type === "added" || line.type === "removed"
              )
            );
            if (hasChanges) {
              changedFiles.push({
                filePath: relativePath,
                oldContent,
                newContent,
                diff,
              });
            }
          }
        }
      }
    });

    // 파일 시스템에서 새로 생성되거나 변경된 파일도 확인
    // snapshot에 없었지만 현재 열려있는 파일 (새로 생성된 파일)
    vscode.workspace.textDocuments.forEach((document) => {
      if (document.uri.scheme === "file") {
        const relativePath = path.relative(
          workspaceFolder.uri.fsPath,
          document.uri.fsPath
        );
        if (
          !relativePath.startsWith("..") &&
          !path.isAbsolute(relativePath) &&
          !fileContentSnapshot.has(relativePath)
        ) {
          // 새로 생성된 파일은 oldContent가 빈 문자열
          const newContent = document.getText();
          if (newContent) {
            const diff = generateDiff("", newContent);
            const hasChanges = diff.some((hunk) =>
              hunk.lines.some(
                (line) => line.type === "added" || line.type === "removed"
              )
            );
            if (hasChanges) {
              changedFiles.push({
                filePath: relativePath,
                oldContent: "",
                newContent,
                diff,
              });
            }
          }
        }
      }
    });

    // 변경된 파일에 대해 diff 표시
    for (const fileChange of changedFiles) {
      await openDiffInEditor(workspaceRoot, {
        file_path: fileChange.filePath,
        old_content: fileChange.oldContent,
        new_content: fileChange.newContent,
        diff: fileChange.diff,
      });
    }
  }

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
        // postBot("🧭 Plan 모드를 준비하고 있어요...");
      }
    }

    // 요청 전 파일 내용 저장
    await saveFileContents();

    await vscode.window.withProgress(
      {
        location: vscode.ProgressLocation.Window,
        title: "DocCo",
        cancellable: false,
      },
      async (progress) => {
        progress.report({ message: "LangGraph 요청 실행 중..." });

        try {
          // 스트리밍 모드 사용
          const result = await session.sendStream(
            trimmed,
            workspaceRoot,
            (message: string) => {
              // progress 메시지를 즉시 표시
              postBot(message);

              // Notification에 진행 상황 표시
              if (message.includes("Phase") || message.includes("Task")) {
                // 진행 중인 작업
                if (message.includes("진행 중") || message.includes("⏳")) {
                  vscode.window.setStatusBarMessage(`DocCo: ${message}`, 3000);
                }
                // 완료된 작업
                else if (message.includes("완료") || message.includes("✅")) {
                  vscode.window.showInformationMessage(`DocCo: ${message}`, {
                    modal: false,
                  });
                }
                // 실패한 작업
                else if (message.includes("실패") || message.includes("❌")) {
                  vscode.window.showWarningMessage(`DocCo: ${message}`, {
                    modal: false,
                  });
                }
              }
            }
          );

          // 최종 결과 처리 (progressLog는 이미 스트리밍으로 표시되었으므로 제외)
          const { progressLog, ...resultWithoutProgress } = result;
          handleServerResult(resultWithoutProgress);

          // 서버에서 fileChanges를 반환하지 않은 경우, 클라이언트에서 파일 변경 감지
          if (!result.fileChanges || result.fileChanges.length === 0) {
            await detectAndShowFileChanges();
          }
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
    const successRate = total > 0 ? (successes / total) * 100 : 0;
    // 변환률: 모든 Task가 성공했을 때 100%, 그 외에는 성공률과 동일
    const conversionRate = successes === total && total > 0 ? 100 : successRate;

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

    // Plan 실행 완료 후 "Running..." 상태 해제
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
          `성공률: ${successRate.toFixed(0)}%, 변환률: ${conversionRate.toFixed(
            0
          )}%`,
          "필요하면 Plan.md를 수정한 뒤 다시 실행해주세요.",
        ].join("\n")
      );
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
        // postBot("✅ 대화 기록을 모두 삭제했습니다.");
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

      // 오류 해결 제안에 대한 사용자 응답 처리
      const normalized = userText.toLowerCase().trim();
      if (
        normalized === "네" ||
        normalized === "해결해볼까요" ||
        normalized === "해결" ||
        normalized === "yes" ||
        normalized.startsWith("해결") ||
        normalized.includes("해결해")
      ) {
        // 최근 오류 정보를 기반으로 새로운 플랜 생성
        const errorContext =
          "이전 Plan 실행 중 발생한 오류를 해결하기 위한 새로운 Plan을 생성합니다.";
        await executeRequest(`/plan ${errorContext}`);
        return;
      }

      await executeRequest(userText);
      return;
    }

    if (msg.type === "apply-diff") {
      const filePath = msg.filePath as string;
      const newContent = msg.newContent as string;
      const fileUri = vscode.Uri.file(path.join(workspaceRoot, filePath));

      try {
        // newContent가 빈 문자열이면 빈 파일로 저장 (파일 삭제 케이스)
        const content = newContent || "";
        await vscode.workspace.fs.writeFile(
          fileUri,
          Buffer.from(content, "utf8")
        );

        const message = content
          ? `✅ ${filePath} 파일 변경사항을 적용했습니다.`
          : `✅ ${filePath} 파일을 삭제했습니다.`;
        postBot(message);
        vscode.window.showInformationMessage(
          content ? `파일 변경사항 적용: ${filePath}` : `파일 삭제: ${filePath}`
        );
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        postBot(`❌ 파일 변경사항 적용 실패: ${errorMsg}`);
        vscode.window.showErrorMessage(`파일 적용 실패: ${errorMsg}`);
      }
      return;
    }

    if (msg.type === "undo-diff") {
      const filePath = msg.filePath as string;
      const oldContent = msg.oldContent as string;
      const fileUri = vscode.Uri.file(path.join(workspaceRoot, filePath));

      try {
        // oldContent가 있으면 파일을 복원 (파일이 삭제된 경우에도 복원 가능)
        const content = oldContent || "";

        // 디렉토리가 없으면 생성
        const dirPath = path.dirname(filePath);
        if (dirPath !== ".") {
          const dirUri = vscode.Uri.file(path.join(workspaceRoot, dirPath));
          try {
            await vscode.workspace.fs.createDirectory(dirUri);
          } catch {
            // 디렉토리가 이미 존재하는 경우 무시
          }
        }

        await vscode.workspace.fs.writeFile(
          fileUri,
          Buffer.from(content, "utf8")
        );

        const message = content
          ? `↶ ${filePath} 파일 변경사항을 되돌렸습니다.`
          : `↶ ${filePath} 파일을 복원했습니다.`;
        postBot(message);
        vscode.window.showInformationMessage(
          content
            ? `파일 변경사항 되돌림: ${filePath}`
            : `파일 복원: ${filePath}`
        );
      } catch (error) {
        const errorMsg = error instanceof Error ? error.message : String(error);
        postBot(`❌ 파일 변경사항 되돌리기 실패: ${errorMsg}`);
        vscode.window.showErrorMessage(`파일 되돌리기 실패: ${errorMsg}`);
      }
      return;
    }
  });

  // 패널이 닫혀도 세션은 유지 (conversationId는 storage에 저장됨)
  // panel.onDidDispose()에서 session.reset() 제거
}

async function openDiffInEditor(
  workspaceRoot: string,
  fileChange: FileChange
): Promise<void> {
  try {
    const filePath = fileChange.file_path;
    const oldContent = fileChange.old_content || "";
    const newContent = fileChange.new_content || "";
    const diff = fileChange.diff || [];

    // 파일 URI 생성
    const fileUri = vscode.Uri.file(path.join(workspaceRoot, filePath));

    // 파일이 존재하는지 확인하고, 없으면 생성
    try {
      await vscode.workspace.fs.stat(fileUri);
    } catch {
      // 파일이 없으면 old_content로 생성
      const dirPath = path.dirname(filePath);
      if (dirPath !== ".") {
        const dirUri = vscode.Uri.file(path.join(workspaceRoot, dirPath));
        try {
          await vscode.workspace.fs.createDirectory(dirUri);
        } catch {
          // 디렉토리가 이미 존재하는 경우 무시
        }
      }
      await vscode.workspace.fs.writeFile(
        fileUri,
        Buffer.from(oldContent, "utf8")
      );
    }

    // Diff 상태 생성 및 등록
    const state = new FileDiffState(
      filePath,
      oldContent,
      newContent,
      diff,
      fileUri
    );
    diffStateManager.addState(state);

    // 파일을 에디터에서 열기 (포커스 유지하여 채팅 패널이 가려지지 않도록)
    const activeEditor = vscode.window.activeTextEditor;
    const viewColumn = activeEditor?.viewColumn || vscode.ViewColumn.Active;
    const editor = await vscode.window.showTextDocument(fileUri, {
      viewColumn: viewColumn,
      preserveFocus: true, // 포커스를 유지하여 채팅 패널이 가려지지 않도록
      preview: true, // 미리보기 모드로 열어서 기존 탭을 덮어쓰지 않도록
    });

    // 에디터에 상태 연결 및 decoration 적용
    await state.setEditor(editor);

    // 활성 상태로 설정
    diffStateManager.setActiveState(state);

    // 파일 상단에 정보 표시 (CodeLens 또는 커맨드 팔레트 안내)
    vscode.window.showInformationMessage(
      `📝 ${path.basename(filePath)} 변경사항이 표시되었습니다. ` +
        `StatusBar에서 변경사항을 확인하고 적용할 수 있습니다.`
    );
  } catch (error) {
    const errorMsg = error instanceof Error ? error.message : String(error);
    vscode.window.showErrorMessage(`Diff 뷰 열기 실패: ${errorMsg}`);
  }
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
      min-height: 100vh;
      max-height: 100vh;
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
      overflow-wrap: break-word;
      max-width: 65%;
      box-sizing: border-box;
      display: block;
      width: fit-content;
    }
    
    .user {
      background: #264f78;
      text-align: right;
      margin-left: auto;
      max-width: 50%;
    }
    
    .bot {
      background: #1a1a1a;
      margin-right: auto;
      max-width: 50%;
    }
    
    .bot.progress {
      background: #1a2a1a;
      border-left: 3px solid #0e639c;
    }
    
    .loader {
      display: inline-block;
      width: 12px;
      height: 12px;
      border: 2px solid #0e639c;
      border-radius: 50%;
      border-top-color: transparent;
      animation: spin 0.8s linear infinite;
      margin-right: 8px;
      vertical-align: middle;
    }
    
    @keyframes spin {
      to { transform: rotate(360deg); }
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

    // 메시지 ID 생성 함수 (키워드 기반)
    // Phase와 Task 번호를 추출하는 함수
    function extractPhaseTask(text) {
      // "Phase 1 — Task 13/28" 형식 추출
      const phaseTaskMatch = text.match(/Phase\s+(\d+)\s*[—\-]\s*Task\s+(\d+)/i);
      if (phaseTaskMatch) {
        const phaseNum = phaseTaskMatch[1];
        const taskNum = phaseTaskMatch[2];
        return {
          phase: parseInt(phaseNum, 10),
          task: parseInt(taskNum, 10),
          key: 'phase' + phaseNum + '-task' + taskNum
        };
      }
      // Phase만 있는 경우
      const phaseMatch = text.match(/Phase\s+(\d+)/i);
      if (phaseMatch) {
        const phaseNum = phaseMatch[1];
        return {
          phase: parseInt(phaseNum, 10),
          task: null,
          key: 'phase' + phaseNum
        };
      }
      // 키워드 기반 ID 개선 - 진행 중과 완료 메시지의 키를 일치시키기
      // 진행 중: "⏳ 워크스페이스 개요를 수집합니다..." → "워크스페이스 개요"
      const progressMatch = text.match(/⏳\s*(.+?)(?:를|을|을|를|합니다|중입니다|중\.\.\.)/);
      if (progressMatch) {
        const key = progressMatch[1].trim();
        return { phase: null, task: null, key: key };
      }
      // 완료: "📂 워크스페이스 개요를 수집했습니다." → "워크스페이스 개요"
      const completeMatch = text.match(/(?:📂|🧰|📝|🗂|💾|✅|❌|⚠️|🔍|☑️)\s*(.+?)(?:를|을|을|를|했습니다|완료|실패)/);
      if (completeMatch) {
        const key = completeMatch[1].trim();
        return { phase: null, task: null, key: key };
      }
      return { phase: null, task: null, key: text.substring(0, 30).replace(/[⏳📂🧰📝🗂💾✅❌⚠️🔍☑️]/g, '').trim() };
    }

    // 진행 중 메시지를 찾는 함수
    function findProgressMessage(phaseTaskKey) {
      const messages = log.querySelectorAll('.message.bot.progress');
      for (const msg of messages) {
        const msgText = msg.textContent || '';
        const msgKey = extractPhaseTask(msgText).key;
        if (msgKey === phaseTaskKey) {
          return msg;
        }
      }
      return null;
    }

    // 같은 Phase 내에서 이전 완료 메시지를 찾는 함수
    function findPreviousCompletedMessage(currentPhase, currentTask) {
      if (currentPhase === null || currentTask === null) {
        return null;
      }
      const messages = log.querySelectorAll('.message.bot:not(.progress)');
      for (let i = messages.length - 1; i >= 0; i--) {
        const msg = messages[i];
        const msgText = msg.textContent || '';
        const msgInfo = extractPhaseTask(msgText);
        
        // 같은 Phase이고, Task 번호가 현재보다 작은 완료 메시지
        if (msgInfo.phase === currentPhase && 
            msgInfo.task !== null && 
            msgInfo.task < currentTask &&
            (msgText.includes('✅') || msgText.includes('완료'))) {
          return msg;
        }
      }
      return null;
    }

    function append(role, text, isProgress = false) {
      // 진행 중 메시지인 경우
      if (isProgress && role === 'bot') {
        const phaseTaskInfo = extractPhaseTask(text);
        
        // 이전 완료 메시지 삭제 (같은 Phase 내에서)
        if (phaseTaskInfo.phase !== null && phaseTaskInfo.task !== null) {
          const prevCompleted = findPreviousCompletedMessage(phaseTaskInfo.phase, phaseTaskInfo.task);
          if (prevCompleted) {
            prevCompleted.remove();
          }
        }
        
        // 키워드 기반 메시지의 경우: 이전 완료 메시지 삭제
        if (phaseTaskInfo.phase === null && phaseTaskInfo.task === null) {
          // 같은 키를 가진 완료 메시지 찾아서 삭제
          const messages = log.querySelectorAll('.message.bot:not(.progress)');
          for (let i = messages.length - 1; i >= 0; i--) {
            const msg = messages[i];
            const msgText = msg.textContent || '';
            const msgInfo = extractPhaseTask(msgText);
            // 같은 키를 가진 완료 메시지 삭제 (진행 중 메시지가 오면)
            // 단, Plan.md/Spec.md 생성, 실행 버튼 안내 메시지는 유지
            if (msgInfo.key === phaseTaskInfo.key && 
                !msgText.includes('Plan.md') && 
                !msgText.includes('Spec.md') && 
                !msgText.includes('실행 버튼')) {
              msg.remove();
              break; // 첫 번째 매칭만 삭제
            }
          }
        }
        
        const div = document.createElement('div');
        div.className = 'message ' + role + ' progress';
        div.setAttribute('data-message-id', phaseTaskInfo.key);
        const loader = document.createElement('span');
        loader.className = 'loader';
        div.appendChild(loader);
        const textNode = document.createTextNode(text);
        div.appendChild(textNode);
        log.appendChild(div);
        log.scrollTop = log.scrollHeight;
        return;
      }

      // 완료 메시지인 경우, 진행 중 메시지를 찾아서 완전히 삭제
      if (role === 'bot' && !isProgress) {
        const phaseTaskInfo = extractPhaseTask(text);
        
        // Phase/Task 관련 메시지가 아닌 경우 (일반 메시지, 명령어 응답 등)
        if (phaseTaskInfo.phase === null && phaseTaskInfo.task === null) {
          // 명령어 응답 메시지는 항상 표시 (/help, /plan, /reset)
          if (text.includes('DocCo LangGraph 모드') || 
              text.includes('사용 가능한 명령어') ||
              text.includes('/plan') ||
              text.includes('/reset') ||
              text.includes('/help') ||
              text.includes('LangGraph 세션을 초기화했습니다') ||
              text.includes('Plan 모드를 시작합니다')) {
            // 진행 중 메시지가 있으면 삭제
            const progressMsg = findProgressMessage(phaseTaskInfo.key);
            if (progressMsg) {
              progressMsg.remove();
            }
            // 명령어 응답 메시지 표시
            const div = document.createElement('div');
            div.className = 'message ' + role;
            div.textContent = text;
            log.appendChild(div);
            log.scrollTop = log.scrollHeight;
            return;
          }
          
          // "Plan.md를 생성했습니다", "Spec.md를 생성했습니다" 같은 특정 메시지만 표시
          if (text.includes('Plan.md를 생성했습니다') || 
              text.includes('Spec.md를 생성했습니다') ||
              text.includes('Spec 초안을 작성했습니다') ||
              text.includes('실행 버튼을 눌러주세요') ||
              text.includes('Plan.md를 수정했습니다')) {
            // Plan/Spec 생성 관련 진행 중 메시지 모두 삭제
            const progressMessages = log.querySelectorAll('.message.bot.progress');
            progressMessages.forEach(msg => {
              const msgText = msg.textContent || '';
              // "Spec 초안", "Plan 초안", "Spec.md", "Plan.md" 관련 진행 중 메시지 삭제
              if (msgText.includes('Spec 초안') || 
                  msgText.includes('Plan 초안') || 
                  msgText.includes('Spec.md') || 
                  msgText.includes('Plan.md') ||
                  msgText.includes('⏳ Spec') ||
                  msgText.includes('⏳ Plan')) {
                msg.remove();
              }
            });
            // 완료 메시지 표시
            const div = document.createElement('div');
            div.className = 'message ' + role;
            div.textContent = text;
            log.appendChild(div);
            log.scrollTop = log.scrollHeight;
            return;
          }
          // 그 외의 일반 메시지는 항상 표시 (진행 중 메시지와 관계없이)
          // 진행 중 메시지가 있으면 삭제
          const progressMsg = findProgressMessage(phaseTaskInfo.key);
          if (progressMsg) {
            progressMsg.remove();
          }
          // 일반 메시지 표시 (명령어 응답이나 특정 메시지가 아닌 경우에도 표시)
          const div = document.createElement('div');
          div.className = 'message ' + role;
          div.textContent = text;
          log.appendChild(div);
          log.scrollTop = log.scrollHeight;
          return;
        }
        
        // Phase/Task 관련 완료 메시지 처리
        const progressMsg = findProgressMessage(phaseTaskInfo.key);

        if (progressMsg) {
          // 진행 중 메시지 완전히 삭제
          progressMsg.remove();
        }

        // 완료 메시지 표시 (진행 중 메시지 삭제 후)
        // 단, 에러 메시지는 별도로 표시
        if (text.includes('❌') || text.includes('실패') || text.includes('오류')) {
          const div = document.createElement('div');
          div.className = 'message ' + role;
          div.textContent = text;
          log.appendChild(div);
          log.scrollTop = log.scrollHeight;
        } else if (text.includes('✅') && text.includes('Phase') && text.includes('Task') && text.includes('완료')) {
          // Phase/Task 완료 메시지 표시
          const div = document.createElement('div');
          div.className = 'message ' + role;
          div.textContent = text;
          log.appendChild(div);
          log.scrollTop = log.scrollHeight;
        }
        return;
      }

      // 일반 메시지 추가
      const div = document.createElement('div');
      div.className = 'message ' + role;
      div.textContent = text;
      log.appendChild(div);
      log.scrollTop = log.scrollHeight;
    }

    window.addEventListener('message', e => {
      if (e.data?.type === 'bot') {
        const text = e.data.text || '';
        // 완료 메시지가 오면 모든 로더 제거
        if (text.includes('완료되었습니다') || 
            text.includes('성공률') || 
            text.includes('변환률') ||
            text.includes('다음 작업을 지시해주세요')) {
          // 모든 진행 중 메시지의 로더 제거
          const progressMessages = log.querySelectorAll('.message.bot.progress');
          progressMessages.forEach(msg => {
            const loader = msg.querySelector('.loader');
            if (loader) {
              loader.remove();
              msg.classList.remove('progress');
            }
          });
        }
        // 진행 중인 작업만 로더 표시 (완료된 작업은 로더 제거)
        const isProgress = text && (
          text.includes('진행 중') || 
          text.includes('⏳')
        ) && !(
          text.includes('완료') ||
          text.includes('✅') ||
          text.includes('❌') ||
          text.includes('실패') ||
          text.includes('완료되었습니다') ||
          text.includes('성공률') ||
          text.includes('변환률')
        );
        append('bot', text, isProgress);
        saveMessage('bot', text);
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
