import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChatSidebar } from "../components/chatbot/ChatSidebar";
import { ChatWindow } from "../components/chatbot/ChatWindow";
import { CopilotSettingsModal } from "../components/chatbot/CopilotSettingsModal";
import { ReportViewerModal } from "../components/chatbot/ReportViewerModal";
import { assistantService } from "../services/assistantService";
import type {
  AssistantStatus,
  ChatMessageItem,
  ConversationSummary,
  ImageAttachmentPayload,
  ProductOpportunityCard,
  ResearchReportItem,
  SavedProductItem,
  SavedSupplierItem,
  SupplierCardItem,
} from "../types/assistant";
import type { User } from "../types/business";

interface CopilotPageProps {
  user: User;
  onReturnToDashboard: () => void;
  onNavigatePath?: (path: string) => void;
}

export const CopilotPage: React.FC<CopilotPageProps> = ({
  user,
  onReturnToDashboard,
  onNavigatePath,
}) => {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [savedProducts, setSavedProducts] = useState<SavedProductItem[]>([]);
  const [savedSuppliers, setSavedSuppliers] = useState<SavedSupplierItem[]>([]);
  const [researchReports, setResearchReports] = useState<ResearchReportItem[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<number | null>(null);
  const [activeTitle, setActiveTitle] = useState<string>("DemandFlow Business Assistant");
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [streamingText, setStreamingText] = useState("");
  const [statusStage, setStatusStage] = useState("Understanding question...");
  const [assistantStatus, setAssistantStatus] = useState<AssistantStatus | null>(null);
  const [streamingEnabled, setStreamingEnabled] = useState(true);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [activeReport, setActiveReport] = useState<ResearchReportItem | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const abortControllerRef = useRef<AbortController | null>(null);

  const savedProductNames = useMemo(
    () => new Set(savedProducts.map((p) => p.name)),
    [savedProducts]
  );

  const savedSupplierNames = useMemo(
    () => new Set(savedSuppliers.map((s) => s.supplier_name)),
    [savedSuppliers]
  );

  useEffect(() => {
    assistantService.getStatus().then(setAssistantStatus).catch(() => {});
    assistantService.listSavedProducts().then(setSavedProducts).catch(() => {});
    assistantService.listSavedSuppliers().then(setSavedSuppliers).catch(() => {});
    assistantService.listReports().then(setResearchReports).catch(() => {});
  }, []);

  const loadConversations = useCallback(async (search?: string) => {
    try {
      const list = await assistantService.listConversations(search);
      setConversations(list);
    } catch {
      // Keep UI responsive
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadConversations(searchQuery);
    }, 180);
    return () => clearTimeout(timer);
  }, [searchQuery, loadConversations]);

  const handleSelectConversation = async (id: number) => {
    setError(null);
    setStreamingText("");
    try {
      const detail = await assistantService.getConversation(id);
      setActiveConversationId(detail.id);
      setActiveTitle(detail.title);
      setMessages(detail.messages);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setActiveTitle("DemandFlow Business Assistant");
    setMessages([]);
    setStreamingText("");
    setError(null);
  };

  const handleRenameConversation = async (id: number, title: string) => {
    try {
      const updated = await assistantService.renameConversation(id, title);
      setConversations((prev) => prev.map((c) => (c.id === id ? updated : c)));
      if (activeConversationId === id) {
        setActiveTitle(updated.title);
      }
    } catch {
      setError("Failed to rename conversation.");
    }
  };

  const handleDeleteConversation = async (id: number) => {
    try {
      await assistantService.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (activeConversationId === id) {
        handleNewChat();
      }
    } catch {
      setError("Failed to delete conversation.");
    }
  };

  const handleClearConversation = async () => {
    if (!activeConversationId) return;
    try {
      await assistantService.clearConversationMessages(activeConversationId);
      setMessages([]);
      setStreamingText("");
      await loadConversations(searchQuery);
    } catch {
      setError("Failed to clear messages.");
    }
  };

  const handleSaveProduct = async (card: ProductOpportunityCard) => {
    try {
      const saved = await assistantService.saveProduct(card, activeConversationId);
      setSavedProducts((prev) => [saved, ...prev.filter((p) => p.id !== saved.id)]);
    } catch {
      setError("Failed to save product.");
    }
  };

  const handleDeleteSavedProduct = async (id: number) => {
    try {
      await assistantService.deleteSavedProduct(id);
      setSavedProducts((prev) => prev.filter((p) => p.id !== id));
    } catch {
      setError("Failed to remove saved product.");
    }
  };

  const handleSaveSupplier = async (card: SupplierCardItem) => {
    try {
      const saved = await assistantService.saveSupplier(card, activeConversationId);
      setSavedSuppliers((prev) => [saved, ...prev.filter((s) => s.id !== saved.id)]);
    } catch {
      setError("Failed to save supplier.");
    }
  };

  const handleDeleteSavedSupplier = async (id: number) => {
    try {
      await assistantService.deleteSavedSupplier(id);
      setSavedSuppliers((prev) => prev.filter((s) => s.id !== id));
    } catch {
      setError("Failed to remove saved supplier.");
    }
  };

  const handleSaveReport = async (msg: ChatMessageItem) => {
    try {
      const firstLine = msg.message.replace(/^#+\s*/gm, "").split("\n").find((l) => l.trim()) || "Business Research Report";
      const report = await assistantService.saveReport({
        conversation_id: activeConversationId,
        title: firstLine.slice(0, 140),
        report_markdown: msg.message,
        structured_data: msg.structured_data ?? undefined,
      });
      setResearchReports((prev) => [report, ...prev]);
    } catch {
      setError("Failed to save research report.");
    }
  };

  const handleDeleteReport = async (id: number) => {
    try {
      await assistantService.deleteReport(id);
      setResearchReports((prev) => prev.filter((r) => r.id !== id));
      if (activeReport?.id === id) {
        setActiveReport(null);
      }
    } catch {
      setError("Failed to delete research report.");
    }
  };

  const handleStopGeneration = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsLoading(false);
    setStreamingText("");
  };

  const handleSendMessage = async (text: string, images?: ImageAttachmentPayload[]) => {
    setError(null);
    setIsLoading(true);
    setStreamingText("");
    setStatusStage(images && images.length > 0 ? "Analyzing attached image..." : "Understanding question...");

    const optimisticAttachments = (images || []).map((img) => ({
      data_url: img.preview_url || `data:${img.mime_type};base64,${img.data_base64}`,
      filename: img.filename || "image",
    }));

    const optimisticUserMsg: ChatMessageItem = {
      id: Date.now(),
      conversation_id: activeConversationId ?? -1,
      role: "user",
      message: text || "Analyze the attached image.",
      structured_data:
        optimisticAttachments.length > 0
          ? { tables: [], charts: [], sources: [], attachments: optimisticAttachments, mode: "user" }
          : undefined,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    let resolvedConvId = activeConversationId;
    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      if (streamingEnabled) {
        await assistantService.streamMessage(
          text,
          activeConversationId,
          {
            onStatus: (stage) => {
              setStatusStage(stage);
            },
            onMeta: (meta) => {
              resolvedConvId = meta.conversation_id;
              setActiveConversationId(meta.conversation_id);
              setActiveTitle(meta.conversation_title);
              setMessages((prev) =>
                prev.map((m) => (m.id === optimisticUserMsg.id ? meta.user_message : m))
              );
            },
            onDelta: (deltaText) => {
              setStreamingText((prev) => prev + deltaText);
            },
            onDone: (assistantMsg) => {
              setStreamingText("");
              setMessages((prev) => [...prev, assistantMsg]);
              const targetPath = assistantMsg.structured_data?.redirect_to;
              if (targetPath && onNavigatePath) {
                setTimeout(() => onNavigatePath(targetPath), 650);
              }
            },
          },
          controller.signal,
          images
        );
      } else {
        const res = await assistantService.sendMessage(text, activeConversationId, images);
        setActiveConversationId(res.conversation_id);
        setActiveTitle(res.conversation_title);
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUserMsg.id),
          res.user_message,
          res.assistant_message,
        ]);
        const targetPath = res.assistant_message.structured_data?.redirect_to;
        if (targetPath && onNavigatePath) {
          setTimeout(() => onNavigatePath(targetPath), 650);
        }
      }
      await loadConversations(searchQuery);
    } catch (err: unknown) {
      setStreamingText("");
      if (err instanceof DOMException && err.name === "AbortError") {
        setError("Generation stopped by user.");
        return;
      }
      try {
        const res = await assistantService.sendMessage(text, resolvedConvId, images);
        setActiveConversationId(res.conversation_id);
        setActiveTitle(res.conversation_title);
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUserMsg.id),
          res.user_message,
          res.assistant_message,
        ]);
        await loadConversations(searchQuery);
      } catch (fallbackErr: unknown) {
        const msg =
          fallbackErr instanceof Error
            ? fallbackErr.message
            : err instanceof Error
            ? err.message
            : "Unable to get a response from DemandFlow Assistant.";
        setError(msg);
      }
    } finally {
      abortControllerRef.current = null;
      setIsLoading(false);
    }
  };

  const handleRetryLast = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    if (lastUser && !isLoading) {
      handleSendMessage(lastUser.message);
    }
  };

  return (
    <div className="flex h-screen w-full overflow-hidden bg-navy-950 text-slate-100">
      <ChatSidebar
        conversations={conversations}
        savedProducts={savedProducts}
        savedSuppliers={savedSuppliers}
        researchReports={researchReports}
        activeConversationId={activeConversationId}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onSelectConversation={handleSelectConversation}
        onNewChat={handleNewChat}
        onRenameConversation={handleRenameConversation}
        onDeleteConversation={handleDeleteConversation}
        onDeleteSavedProduct={handleDeleteSavedProduct}
        onDeleteSavedSupplier={handleDeleteSavedSupplier}
        onAskAboutSavedProduct={(name) =>
          handleSendMessage(`Create a complete business plan for ${name}`)
        }
        onOpenReport={setActiveReport}
        onDeleteReport={handleDeleteReport}
        onOpenSettings={() => setSettingsOpen(true)}
        onReturnToDashboard={onReturnToDashboard}
        user={user}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
      />

      <ChatWindow
        conversationTitle={activeTitle}
        messages={messages}
        savedProductNames={savedProductNames}
        savedSupplierNames={savedSupplierNames}
        streamingText={streamingText}
        statusStage={statusStage}
        assistantStatus={assistantStatus}
        isLoading={isLoading}
        error={error}
        onSendMessage={handleSendMessage}
        onStopGeneration={handleStopGeneration}
        onRetryLast={handleRetryLast}
        onSaveProduct={handleSaveProduct}
        onSaveSupplier={handleSaveSupplier}
        onSaveReport={handleSaveReport}
        onClearConversation={handleClearConversation}
        onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        onNavigatePath={onNavigatePath}
        hasActiveConversation={activeConversationId !== null}
      />

      <CopilotSettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        user={user}
        assistantStatus={assistantStatus}
        streamingEnabled={streamingEnabled}
        onToggleStreaming={setStreamingEnabled}
      />

      <ReportViewerModal report={activeReport} onClose={() => setActiveReport(null)} />
    </div>
  );
};
