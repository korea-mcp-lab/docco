import * as vscode from "vscode";
import { LangGraphClient, ChatResult, ChatPayload } from "./langraphClient";

export class LangGraphSession {
  private conversationId: string | undefined;
  private readonly client: LangGraphClient;
  private readonly workspaceRoot: string | undefined;
  private readonly storage: vscode.Memento | undefined;

  constructor(
    client?: LangGraphClient,
    workspaceRoot?: string,
    storage?: vscode.Memento
  ) {
    this.client = client ?? new LangGraphClient();
    this.workspaceRoot = workspaceRoot;
    this.storage = storage;
    
    // storage에서 conversationId 로드
    if (workspaceRoot && storage) {
      this.conversationId = this.loadConversationId(workspaceRoot);
    }
  }

  private getStorageKey(workspaceRoot: string): string {
    return `docco:conversation:${workspaceRoot}`;
  }

  private loadConversationId(workspaceRoot: string): string | undefined {
    if (!this.storage) {
      return undefined;
    }
    try {
      const key = this.getStorageKey(workspaceRoot);
      return this.storage.get<string>(key);
    } catch (error) {
      console.error("Failed to load conversationId from storage:", error);
      return undefined;
    }
  }

  private async saveConversationId(
    workspaceRoot: string,
    conversationId: string
  ): Promise<void> {
    if (!this.storage) {
      return;
    }
    try {
      const key = this.getStorageKey(workspaceRoot);
      await this.storage.update(key, conversationId);
    } catch (error) {
      console.error("Failed to save conversationId to storage:", error);
    }
  }

  private async clearConversationId(workspaceRoot: string): Promise<void> {
    if (!this.storage) {
      return;
    }
    try {
      const key = this.getStorageKey(workspaceRoot);
      await this.storage.update(key, undefined);
    } catch (error) {
      console.error("Failed to clear conversationId from storage:", error);
    }
  }

  async send(input: string, workspace?: string): Promise<ChatResult> {
    const payload: ChatPayload = { input };
    const workspaceToUse = workspace || this.workspaceRoot;
    
    if (workspaceToUse) {
      payload.workspace = workspaceToUse;
    }
    if (this.conversationId) {
      payload.conversationId = this.conversationId;
    }

    const result = await this.client.chat(payload);

    if (result.conversationId) {
      const previousId = this.conversationId;
      this.conversationId = result.conversationId;
      
      // conversationId가 변경되었거나 새로 생성된 경우 storage에 저장
      if (previousId !== result.conversationId && workspaceToUse) {
        await this.saveConversationId(workspaceToUse, result.conversationId);
      }
    }

    return result;
  }

  async sendStream(
    input: string,
    workspace: string,
    onProgress: (message: string) => void
  ): Promise<ChatResult> {
    const payload: ChatPayload = { input };
    const workspaceToUse = workspace || this.workspaceRoot;
    
    if (workspaceToUse) {
      payload.workspace = workspaceToUse;
    }
    if (this.conversationId) {
      payload.conversationId = this.conversationId;
    }

    const result = await this.client.chatStream(payload, onProgress);

    if (result.conversationId) {
      const previousId = this.conversationId;
      this.conversationId = result.conversationId;
      
      // conversationId가 변경되었거나 새로 생성된 경우 storage에 저장
      if (previousId !== result.conversationId && workspaceToUse) {
        await this.saveConversationId(workspaceToUse, result.conversationId);
      }
    }

    return result;
  }

  async reset(): Promise<void> {
    const previousId = this.conversationId;
    this.conversationId = undefined;
    
    // storage에서도 삭제
    if (previousId && this.workspaceRoot) {
      await this.clearConversationId(this.workspaceRoot);
    }
  }

  getCurrentConversationId(): string | undefined {
    return this.conversationId;
  }
}
