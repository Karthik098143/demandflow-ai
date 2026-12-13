import React, { useEffect, useRef } from "react";
import { AlertCircle, Cpu, Download, Eraser, Menu, Sparkles } from "lucide-react";
import type {
  AssistantStatus,
  ChatMessageItem,
  ImageAttachmentPayload,
  ProductOpportunityCard,
  SupplierCardItem,
} from "../../types/assistant";
import { parseUtcDate } from "../../utils/date";
import { renderFormattedMarkdown } from "../../utils/markdown";
import { ChatInput } from "./ChatInput";
import { ChatMessage } from "./ChatMessage";
import { SuggestedQuestions } from "./SuggestedQuestions";
import { TypingIndicator } from "./TypingIndicator";

interface ChatWindowProps {
  conversationTitle: string;
  messages: ChatMessageItem[];
  savedProductNames: Set<string>;
  savedSupplierNames: Set<string>;
  streamingText: string;
  statusStage: string;
  assistantStatus: AssistantStatus | null;
  isLoading: boolean;
  error: string | null;
  onSendMessage: (message: string, images?: ImageAttachmentPayload[]) => void;
  onStopGeneration: () => void;
  onRetryLast: () => void;
  onSaveProduct: (card: ProductOpportunityCard) => void;
  onSaveSupplier: (card: SupplierCardItem) => void;
  onSaveReport: (message: ChatMessageItem) => void;
  onClearConversation: () => void;
  onOpenMobileSidebar: () => void;
  onNavigatePath?: (path: string) => void;
  hasActiveConversation: boolean;
}

export const ChatWindow: React.FC<ChatWindowProps> = ({
  conversationTitle,
  messages,
  savedProductNames,
  savedSupplierNames,
  streamingText,
  statusStage,
  assistantStatus,
  isLoading,
  error,
  onSendMessage,
  onStopGeneration,
  onRetryLast,
  onSaveProduct,
  onSaveSupplier,
  onSaveReport,
  onClearConversation,
  onOpenMobileSidebar,
  onNavigatePath,
  hasActiveConversation,
}) => {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText, isLoading, statusStage]);

  const lastAssistantIdx = [...messages]
    .reverse()
    .findIndex((m) => m.role === "assistant");
  const actualLastAssistantId =
    lastAssistantIdx >= 0 ? messages[messages.length - 1 - lastAssistantIdx].id : null;

  const handleExportMarkdown = () => {
    if (messages.length === 0) return;
    const lines = [
      `# ${conversationTitle}`,
      `_Exported from DemandFlow AI Assistant on ${new Date().toLocaleString()}_`,
      "",
      ...messages.map((m) => {
        const who = m.role === "user" ? "User" : "DemandFlow AI Assistant";
        const ts = parseUtcDate(m.created_at).toLocaleString();
        return `## ${who} (${ts})\n\n${m.message}\n`;
      }),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${conversationTitle.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="relative flex h-full min-w-0 flex-1 flex-col overflow-x-hidden bg-gradient-to-b from-navy-950 via-[#070d1d] to-navy-950">
      {/* Top Bar */}
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 bg-navy-900/75 px-4 py-3 backdrop-blur-xl">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onOpenMobileSidebar}
            className="rounded-lg border border-slate-800 p-2 text-slate-300 hover:bg-slate-800 lg:hidden"
            aria-label="Open sidebar"
          >
            <Menu className="h-4 w-4" />
          </button>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-white sm:text-base">{conversationTitle}</h2>
              {assistantStatus && (
                <span className="hidden items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300 sm:inline-flex">
                  <Cpu className="h-3 w-3" />
                  {assistantStatus.gemini_configured
                    ? `${assistantStatus.gemini_model} • ${assistantStatus.tools_count} Tools`
                    : `Local BI • ${assistantStatus.tools_count} Tools`}
                </span>
              )}
            </div>
            <p className="text-[11px] text-slate-400">
              Universal Product Research, Market Intelligence, ML Forecasting &amp; Business SQL
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleExportMarkdown}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-navy-900 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-blue-500/40 hover:text-white"
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Export</span>
            </button>
          )}
          {hasActiveConversation && messages.length > 0 && (
            <button
              type="button"
              onClick={onClearConversation}
              disabled={isLoading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-800 bg-navy-900 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:border-rose-500/40 hover:bg-rose-500/10 hover:text-rose-200 disabled:opacity-50"
            >
              <Eraser className="h-3.5 w-3.5" />
              Clear Chat
            </button>
          )}
        </div>
      </header>

      {/* Main Message Area */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 && !isLoading ? (
          <SuggestedQuestions onSelect={onSendMessage} disabled={isLoading} />
        ) : (
          <div className="mx-auto w-full min-w-0 max-w-4xl space-y-5">
            {messages.map((msg) => (
              <ChatMessage
                key={msg.id}
                message={msg}
                savedProductNames={savedProductNames}
                savedSupplierNames={savedSupplierNames}
                isLastAssistant={msg.id === actualLastAssistantId}
                onRetry={onRetryLast}
                onSelectFollowUp={onSendMessage}
                onSaveProduct={onSaveProduct}
                onSaveSupplier={onSaveSupplier}
                onSaveReport={onSaveReport}
                onNavigatePath={onNavigatePath}
                disabled={isLoading}
              />
            ))}

            {streamingText && (
              <div className="flex items-start gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-lg shadow-blue-500/20">
                  <Sparkles className="h-4 w-4 animate-pulse" />
                </div>
                <div className="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-slate-800 bg-navy-900/85 p-4 text-sm leading-relaxed text-slate-200">
                  <div className="mb-1 text-xs font-semibold text-blue-300">
                    DemandFlow Assistant
                  </div>
                  <div className="space-y-1">{renderFormattedMarkdown(streamingText, onNavigatePath)}</div>
                </div>
              </div>
            )}

            {isLoading && !streamingText && <TypingIndicator stage={statusStage} />}

            {error && (
              <div className="flex items-center gap-2.5 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
                <span>{error}</span>
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Bottom Input */}
      <ChatInput onSend={onSendMessage} onStop={onStopGeneration} loading={isLoading} />
    </div>
  );
};
