import { LangGraphClient, ChatResult, ChatPayload } from "./langraphClient";

export class LangGraphSession {
  private conversationId: string | undefined;
  private readonly client: LangGraphClient;

  constructor(client?: LangGraphClient) {
    this.client = client ?? new LangGraphClient();
  }

  async send(input: string, workspace?: string): Promise<ChatResult> {
    const payload: ChatPayload = { input };
    if (workspace) {
      payload.workspace = workspace;
    }
    if (this.conversationId) {
      payload.conversationId = this.conversationId;
    }

    const result = await this.client.chat(payload);

    if (result.conversationId) {
      this.conversationId = result.conversationId;
    }

    return result;
  }

  reset(): void {
    this.conversationId = undefined;
  }

  getCurrentConversationId(): string | undefined {
    return this.conversationId;
  }
}

