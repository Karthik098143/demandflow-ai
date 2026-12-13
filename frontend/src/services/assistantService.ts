import { apiClient, getStoredToken } from "./api";
import type {
  AssistantStatus,
  ChatMessageItem,
  ChatResponsePayload,
  ConversationDetail,
  ConversationSummary,
  ImageAttachmentPayload,
  ProductOpportunityCard,
  ResearchReportItem,
  SavedProductItem,
  SavedSupplierItem,
  StructuredAssistantData,
  SupplierCardItem,
} from "../types/assistant";

export const assistantService = {
  async getStatus(): Promise<AssistantStatus> {
    const res = await apiClient.get<AssistantStatus>("/assistant/status");
    return res.data;
  },

  async listConversations(search?: string): Promise<ConversationSummary[]> {
    const res = await apiClient.get<ConversationSummary[]>("/assistant/conversations", {
      params: search ? { search } : undefined,
    });
    return res.data;
  },

  async createConversation(title = "New Chat"): Promise<ConversationSummary> {
    const res = await apiClient.post<ConversationSummary>("/assistant/conversations", { title });
    return res.data;
  },

  async getConversation(conversationId: number): Promise<ConversationDetail> {
    const res = await apiClient.get<ConversationDetail>(`/assistant/conversations/${conversationId}`);
    return res.data;
  },

  async renameConversation(conversationId: number, title: string): Promise<ConversationSummary> {
    const res = await apiClient.patch<ConversationSummary>(`/assistant/conversations/${conversationId}`, { title });
    return res.data;
  },

  async deleteConversation(conversationId: number): Promise<void> {
    await apiClient.delete(`/assistant/conversations/${conversationId}`);
  },

  async clearConversationMessages(conversationId: number): Promise<void> {
    await apiClient.delete(`/assistant/conversations/${conversationId}/messages`);
  },

  async sendMessage(
    message: string,
    conversationId?: number | null,
    images?: ImageAttachmentPayload[]
  ): Promise<ChatResponsePayload> {
    const res = await apiClient.post<ChatResponsePayload>("/assistant/chat", {
      message,
      conversation_id: conversationId ?? null,
      images: (images || []).map(({ data_base64, mime_type, filename }) => ({
        data_base64,
        mime_type,
        filename,
      })),
    });
    return res.data;
  },

  async listSavedProducts(): Promise<SavedProductItem[]> {
    const res = await apiClient.get<SavedProductItem[]>("/assistant/saved-products");
    return res.data;
  },

  async saveProduct(
    card: ProductOpportunityCard,
    conversationId?: number | null
  ): Promise<SavedProductItem> {
    const res = await apiClient.post<SavedProductItem>("/assistant/saved-products", {
      conversation_id: conversationId ?? null,
      name: card.name,
      category: card.category,
      opportunity_score: card.opportunity_score,
      confidence: card.confidence,
      wholesale_price_range: card.wholesale_price_range,
      selling_price_range: card.selling_price_range,
      margin_potential: card.margin_potential,
      investment_required: card.investment_required,
      estimated_demand: card.estimated_demand,
      risk_level: card.risk_level,
    });
    return res.data;
  },

  async deleteSavedProduct(id: number): Promise<void> {
    await apiClient.delete(`/assistant/saved-products/${id}`);
  },

  async listSavedSuppliers(): Promise<SavedSupplierItem[]> {
    const res = await apiClient.get<SavedSupplierItem[]>("/assistant/saved-suppliers");
    return res.data;
  },

  async saveSupplier(
    card: SupplierCardItem,
    conversationId?: number | null
  ): Promise<SavedSupplierItem> {
    const res = await apiClient.post<SavedSupplierItem>("/assistant/saved-suppliers", {
      conversation_id: conversationId ?? null,
      supplier_name: card.supplier_name,
      product: card.product,
      location: card.location,
      listed_price: card.listed_price,
      moq: card.moq,
      website: card.website,
      contact_info: card.contact_info,
      source_url: card.source_url,
      source_name: card.source_name,
      verification_status: card.verification_status,
    });
    return res.data;
  },

  async deleteSavedSupplier(id: number): Promise<void> {
    await apiClient.delete(`/assistant/saved-suppliers/${id}`);
  },

  async listReports(): Promise<ResearchReportItem[]> {
    const res = await apiClient.get<ResearchReportItem[]>("/assistant/reports");
    return res.data;
  },

  async saveReport(payload: {
    conversation_id?: number | null;
    title: string;
    summary?: string;
    report_markdown: string;
    structured_data?: StructuredAssistantData | null;
  }): Promise<ResearchReportItem> {
    const res = await apiClient.post<ResearchReportItem>("/assistant/reports", payload);
    return res.data;
  },

  async deleteReport(id: number): Promise<void> {
    await apiClient.delete(`/assistant/reports/${id}`);
  },

  async streamMessage(
    message: string,
    conversationId: number | null,
    callbacks: {
      onStatus?: (stage: string) => void;
      onMeta?: (meta: { conversation_id: number; conversation_title: string; user_message: ChatMessageItem }) => void;
      onDelta?: (deltaText: string) => void;
      onDone?: (assistantMessage: ChatMessageItem) => void;
    },
    signal?: AbortSignal,
    images?: ImageAttachmentPayload[]
  ): Promise<void> {
    const token = getStoredToken();
    const response = await fetch("/api/assistant/chat/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
        images: (images || []).map(({ data_base64, mime_type, filename }) => ({
          data_base64,
          mime_type,
          filename,
        })),
      }),
      signal,
    });

    if (!response.ok || !response.body) {
      let detail = `Request failed with status ${response.status}`;
      try {
        const errJson = await response.json();
        detail = errJson.detail || detail;
      } catch {
        // ignore parse failure
      }
      throw new Error(detail);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";

      for (const block of events) {
        const lines = block.split("\n");
        let eventName = "message";
        let dataLine = "";
        for (const line of lines) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLine += line.slice(5).trim();
          }
        }
        if (!dataLine) continue;
        const parsed = JSON.parse(dataLine);
        if (eventName === "status" && callbacks.onStatus) {
          callbacks.onStatus(parsed.stage || "Understanding question...");
        } else if (eventName === "meta" && callbacks.onMeta) {
          callbacks.onMeta(parsed);
        } else if (eventName === "delta" && callbacks.onDelta) {
          callbacks.onDelta(parsed.text || "");
        } else if (eventName === "done" && callbacks.onDone) {
          callbacks.onDone(parsed.assistant_message);
        }
      }
    }
  },
};
