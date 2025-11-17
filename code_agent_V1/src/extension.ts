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

    // 문서 변경 이벤트 리스너 등록
    this.documentChangeListener = vscode.workspace.onDidChangeTextDocument(
      (event) => {
        // 해당 파일의 변경사항만 처리
        if (event.document.uri.toString() === this.uri.toString()) {
          // 문서 변경 후 decoration 재적용
          // 약간의 지연을 두어 문서 변경이 완전히 반영된 후 decoration 적용
          setTimeout(() => {
            this.applyDecorations();
          }, 10);
        }
      }
    );

    // 파일을 old_content로 설정하고, diff를 기반으로 변경사항을 시각적으로 표시
    await this.ensureOldContent();
    await this.insertAddedLinesTemporarily();

    // 문서 변경 이벤트를 기다린 후 decoration 적용
    // 문서 변경이 완료된 후 decoration 적용을 위해 약간의 지연
    await new Promise((resolve) => setTimeout(resolve, 100));

    this.applyDecorations();
  }

  private async ensureOldContent(): Promise<void> {
    if (!this.editor) {
      return;
    }

    const currentContent = this.editor.document.getText();
    if (
      currentContent !== this.oldContent &&
      !this.isTemporaryContent(currentContent)
    ) {
      // 현재 내용이 old_content와 다르고 임시 삽입된 내용도 아니면 old_content로 복원
      const edit = new vscode.WorkspaceEdit();
      const fullRange = new vscode.Range(
        this.editor.document.positionAt(0),
        this.editor.document.positionAt(currentContent.length)
      );
      edit.replace(this.uri, fullRange, this.oldContent);
      await vscode.workspace.applyEdit(edit);
    }
  }

  private isTemporaryContent(content: string): boolean {
    // 임시로 삽입된 내용인지 확인 (old_content에 추가된 라인이 삽입된 상태)
    // 간단한 방법: 라인 수가 old_content보다 많으면 임시 내용일 가능성
    const oldLines = this.oldContent.split("\n").length;
    const currentLines = content.split("\n").length;
    return currentLines > oldLines;
  }

  private async insertAddedLinesTemporarily(): Promise<void> {
    if (!this.editor) {
      return;
    }

    const document = this.editor.document;
    const currentContent = document.getText();

    // 이미 임시 내용이 삽입되어 있는지 확인
    if (this.isTemporaryContent(currentContent)) {
      return;
    }

    // old_content를 기반으로 추가된 라인을 삽입
    const edit = new vscode.WorkspaceEdit();

    // diff를 역순으로 적용 (뒤에서부터 수정하여 라인 번호가 변경되지 않도록)
    const edits: { line: number; text: string }[] = [];

    let oldLineIdx = 0; // old_content의 라인 인덱스
    let currentLineIdx = 0; // 현재 문서의 라인 인덱스

    for (const hunk of this.diff) {
      // hunk 시작 위치로 이동 (old_content 기준)
      const hunkStartOld = hunk.old_start - 1; // 0-based

      // old_content에서 hunk 시작 위치까지 이동
      while (oldLineIdx < hunkStartOld && oldLineIdx < document.lineCount) {
        oldLineIdx++;
        currentLineIdx++;
      }

      let hunkStartLine = currentLineIdx;
      let addedLines: string[] = [];
      let removedCount = 0;

      // hunk 내의 라인들을 순회하면서 추가된 라인을 수집
      for (const line of hunk.lines) {
        if (line.type === "removed") {
          removedCount++;
          oldLineIdx++;
          currentLineIdx++;
        } else if (line.type === "added") {
          addedLines.push(line.content);
          // old_content에는 이 라인이 없으므로 oldLineIdx는 증가하지 않음
          // currentLineIdx는 나중에 추가될 때 증가
        } else {
          oldLineIdx++;
          currentLineIdx++;
        }
      }

      // 추가된 라인을 삭제된 라인 다음 위치에 삽입
      if (addedLines.length > 0) {
        const insertLine = hunkStartLine + removedCount;
        if (insertLine >= 0 && insertLine <= document.lineCount) {
          try {
            edits.push({
              line: insertLine,
              text: addedLines.join("\n") + (addedLines.length > 0 ? "\n" : ""),
            });
          } catch {
            // 무시
          }
        }
      }
    }

    // 역순으로 적용 (뒤에서부터 수정하여 라인 번호가 변경되지 않도록)
    for (let i = edits.length - 1; i >= 0; i--) {
      const editItem = edits[i];
      if (!editItem) {
        continue;
      }
      const { line, text } = editItem;
      let insertPos: vscode.Position;
      if (line < document.lineCount) {
        insertPos = document.lineAt(line).range.start;
      } else {
        // 파일 끝에 삽입
        const lastLine = document.lineAt(document.lineCount - 1);
        insertPos = lastLine.range.end;
      }
      edit.insert(this.uri, insertPos, text);
    }

    if (edits.length > 0) {
      await vscode.workspace.applyEdit(edit);
    }
  }

  private applyDecorations(): void {
    if (!this.editor) {
      return;
    }

    const document = this.editor.document;
    const removedRanges: vscode.Range[] = [];
    const addedRanges: vscode.Range[] = [];

    // 현재 문서는 old_content + 추가된 라인이 삽입된 상태
    // diff hunk를 정확히 따라가며 decoration 범위 계산
    const oldLines = this.oldContent.split("\n");

    // old_content와 현재 문서를 비교하여 정확한 라인 매핑
    let oldLineIdx = 0; // old_content의 라인 인덱스
    let currentLineIdx = 0; // 현재 문서의 라인 인덱스

    for (const hunk of this.diff) {
      // hunk 시작 위치로 이동 (old_content 기준)
      const hunkStartOld = hunk.old_start - 1; // 0-based

      // old_content에서 hunk 시작 위치까지 이동
      while (oldLineIdx < hunkStartOld && oldLineIdx < oldLines.length) {
        oldLineIdx++;
        currentLineIdx++;
      }

      const hunkStartCurrentLine = currentLineIdx;
      let removedCount = 0;
      let addedLinesInHunk: string[] = [];

      // hunk 내의 라인들을 순회하면서 removed/added 수집
      // insertAddedLinesTemporarily와 동일한 로직 사용
      for (const line of hunk.lines) {
        if (line.type === "removed") {
          removedCount++;
        } else if (line.type === "added") {
          addedLinesInHunk.push(line.content);
        }
      }

      // 삭제된 라인 표시 (old_content의 해당 라인)
      for (let i = 0; i < removedCount; i++) {
        const lineIdx = hunkStartCurrentLine + i;
        if (lineIdx >= 0 && lineIdx < document.lineCount) {
          try {
            const line = document.lineAt(lineIdx);
            // 빈 라인은 decoration에서 제외 (시각적으로 이상함)
            if (line.text.trim().length > 0) {
              removedRanges.push(line.range);
            }
          } catch {
            // 무시
          }
        }
      }

      // 추가된 라인 표시 (removed 라인 다음에 삽입된 위치)
      // insertAddedLinesTemporarily에서 insertLine = hunkStartLine + removedCount로 계산했으므로
      // 동일하게 적용
      for (let i = 0; i < addedLinesInHunk.length; i++) {
        const lineIdx = hunkStartCurrentLine + removedCount + i;
        if (lineIdx >= 0 && lineIdx < document.lineCount) {
          try {
            const line = document.lineAt(lineIdx);
            const addedLineContent = addedLinesInHunk[i];
            // 빈 라인은 decoration에서 제외 (시각적으로 이상함)
            // added 라인 자체가 빈 라인이 아니고, 현재 라인도 빈 라인이 아닌 경우만 표시
            if (
              addedLineContent &&
              addedLineContent.trim().length > 0 &&
              line.text.trim().length > 0
            ) {
              addedRanges.push(line.range);
            }
          } catch {
            // 무시
          }
        }
      }

      // 다음 hunk를 위해 인덱스 업데이트
      // hunk 내의 라인들을 순회하면서 인덱스 업데이트
      for (const line of hunk.lines) {
        if (line.type === "removed") {
          oldLineIdx++;
          currentLineIdx++;
        } else if (line.type === "added") {
          currentLineIdx++;
          // old_content에는 이 라인이 없으므로 oldLineIdx는 증가하지 않음
        } else {
          // unchanged 라인
          oldLineIdx++;
          currentLineIdx++;
        }
      }
    }

    this.editor.setDecorations(this.removedDecoration, removedRanges);
    this.editor.setDecorations(this.addedDecoration, addedRanges);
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
    if (this.isApplied) {
      // 이미 적용된 경우 old_content로 복원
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
    } else {
      // 아직 적용되지 않은 경우, 임시로 삽입된 추가 라인을 제거하고 old_content로 복원
      if (this.editor) {
        const edit = new vscode.WorkspaceEdit();
        const fullRange = new vscode.Range(
          this.editor.document.positionAt(0),
          this.editor.document.positionAt(this.editor.document.getText().length)
        );
        edit.replace(this.uri, fullRange, this.oldContent);
        await vscode.workspace.applyEdit(edit);
        // old_content로 복원한 후 다시 추가 라인을 삽입하여 diff 표시
        await this.insertAddedLinesTemporarily();
      }
    }
    this.applyDecorations();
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

  private clearDecorations(): void {
    if (this.editor) {
      this.editor.setDecorations(this.removedDecoration, []);
      this.editor.setDecorations(this.addedDecoration, []);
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

    if (result.fileChanges && result.fileChanges.length > 0) {
      // Open diff view in editor for each file change
      result.fileChanges.forEach((fileChange) => {
        openDiffInEditor(workspaceRoot, fileChange);
      });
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
            const hasChanges = diff.some(
              (hunk) =>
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
            const hasChanges = diff.some(
              (hunk) =>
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
        postBot("🧭 Plan 모드를 준비하고 있어요...");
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
          const result = await session.send(trimmed, workspaceRoot);
          handleServerResult(result);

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

    // 파일을 에디터에서 열기
    const activeEditor = vscode.window.activeTextEditor;
    const viewColumn = activeEditor?.viewColumn || vscode.ViewColumn.Active;
    const editor = await vscode.window.showTextDocument(fileUri, {
      viewColumn: viewColumn,
      preserveFocus: false,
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
