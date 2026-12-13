import React, { useState } from "react";
import {
  ArrowUpRight,
  Check,
  Clock,
  Copy,
  Database,
  Download,
  ExternalLink,
  FilePlus2,
  RotateCcw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  User as UserIcon,
  Wrench,
} from "lucide-react";
import type { ChatMessageItem, ProductOpportunityCard, SupplierCardItem } from "../../types/assistant";
import { parseUtcDate } from "../../utils/date";
import { renderFormattedMarkdown } from "../../utils/markdown";
import { ChatCharts } from "./ChatCharts";
import { ChatTables } from "./ChatTables";
import { CitationList } from "./CitationList";
import { CompetitorCards } from "./CompetitorCards";
import { FinancialSummaryCard } from "./FinancialSummaryCard";
import { ProductCards } from "./ProductCards";
import { SupplierCards } from "./SupplierCards";

interface ChatMessageProps {
  message: ChatMessageItem;
  savedProductNames?: Set<string>;
  savedSupplierNames?: Set<string>;
  onRetry?: () => void;
  onSelectFollowUp?: (question: string) => void;
  onSaveProduct?: (card: ProductOpportunityCard) => void;
  onSaveSupplier?: (card: SupplierCardItem) => void;
  onSaveReport?: (message: ChatMessageItem) => void;
  onNavigatePath?: (path: string) => void;
  isLastAssistant?: boolean;
  disabled?: boolean;
}

export const ChatMessage: React.FC<ChatMessageProps> = ({
  message,
  savedProductNames,
  savedSupplierNames,
  onRetry,
  onSelectFollowUp,
  onSaveProduct,
  onSaveSupplier,
  onSaveReport,
  onNavigatePath,
  isLastAssistant,
  disabled = false,
}) => {
  const [copied, setCopied] = useState(false);
  const [savedReport, setSavedReport] = useState(false);
  const [feedback, setFeedback] = useState<"up" | "down" | null>(null);
  const [showTools, setShowTools] = useState(false);
  const isUser = message.role === "user";

  const timeLabel = parseUtcDate(message.created_at).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.message);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  if (isUser) {
    const userAttachments = message.structured_data?.attachments || [];
    return (
      <div className="animate-fade-in-up flex justify-end gap-3">
        <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-gradient-to-br from-blue-600 to-violet-600 px-4 py-3 text-sm text-white shadow-lg shadow-blue-600/20">
          {userAttachments.length > 0 && (
            <div className="mb-2 flex flex-wrap gap-2">
              {userAttachments.map((att, idx) => (
                <img
                  key={`${att.filename || "img"}-${idx}`}
                  src={att.data_url}
                  alt={att.filename || "Attached product"}
                  className="max-h-44 max-w-[220px] rounded-xl border border-white/20 object-cover shadow"
                />
              ))}
            </div>
          )}
          <p className="whitespace-pre-wrap leading-relaxed">{message.message}</p>
          <div className="mt-1.5 text-right text-[11px] text-blue-100/80">{timeLabel}</div>
        </div>
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-700 bg-navy-800 text-slate-200">
          <UserIcon className="h-4 w-4" />
        </div>
      </div>
    );
  }

  const structured = message.structured_data;
  const followUps = structured?.follow_ups || [];

  return (
    <div className="animate-fade-in-up flex items-start gap-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-lg shadow-blue-500/25">
        <Sparkles className="h-4 w-4" />
      </div>

      <div className="min-w-0 flex-1 overflow-hidden rounded-2xl rounded-tl-sm border border-slate-800/90 bg-navy-900/90 p-4 shadow-lg shadow-black/20 backdrop-blur-sm">
        <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-white">DemandFlow Copilot</span>
            {structured?.sources && structured.sources.length > 0 && (
              <button
                type="button"
                onClick={() => setShowTools((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-medium text-emerald-300 transition hover:border-emerald-400/50"
                title="Click to inspect data tools used"
              >
                <Database className="h-2.5 w-2.5" />
                Verified Data ({structured.sources.length})
              </button>
            )}
          </div>

          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            {structured?.latency_ms != null && (
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {(structured.latency_ms / 1000).toFixed(1)}s
              </span>
            )}
            <span>{timeLabel}</span>
          </div>
        </div>

        {/* Collapsible Technical Tool Provenance */}
        {showTools && structured?.sources && structured.sources.length > 0 && (
          <div className="mb-3 flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-800 bg-navy-950/75 px-3 py-2">
            <span className="inline-flex items-center gap-1 text-[10px] uppercase tracking-wider text-slate-400">
              <Wrench className="h-2.5 w-2.5" />
              {structured.model_used || "Copilot"}:
            </span>
            {structured.sources.map((src) => (
              <span
                key={src}
                className="rounded-md border border-slate-800 bg-navy-900 px-1.5 py-0.5 font-mono text-[10px] text-blue-300"
              >
                {src}
              </span>
            ))}
          </div>
        )}

        <div className="space-y-1">{renderFormattedMarkdown(message.message, onNavigatePath)}</div>

        {structured?.action_links && structured.action_links.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {structured.action_links.map((act, idx) =>
              act.external || /^https?:\/\//i.test(act.url) ? (
                <a
                  key={`${act.url}-${idx}`}
                  href={act.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  title={act.description || act.url}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-blue-500/40 bg-blue-500/15 px-3 py-1.5 text-xs font-medium text-blue-200 transition hover:border-blue-400 hover:bg-blue-500/25 hover:text-white"
                >
                  {act.label}
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              ) : (
                <button
                  key={`${act.url}-${idx}`}
                  type="button"
                  onClick={() => {
                    if (onNavigatePath) {
                      onNavigatePath(act.url);
                    } else {
                      window.location.href = act.url;
                    }
                  }}
                  title={act.description || act.url}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-violet-500/40 bg-violet-500/15 px-3 py-1.5 text-xs font-medium text-violet-200 transition hover:border-violet-400 hover:bg-violet-500/25 hover:text-white"
                >
                  {act.label}
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </button>
              )
            )}
          </div>
        )}

        {structured?.generated_images && structured.generated_images.length > 0 && (
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {structured.generated_images.map((gimg, idx) => (
              <div
                key={`gen-${idx}`}
                className="overflow-hidden rounded-xl border border-slate-800 bg-navy-950/90 p-2.5"
              >
                <img
                  src={gimg.data_url}
                  alt={gimg.caption || "Generated Product Preview"}
                  className="h-52 w-full rounded-lg object-cover"
                />
                <div className="mt-2 flex items-center justify-between gap-2 text-[11px] text-slate-300">
                  <span className="truncate font-medium">{gimg.caption || "Generated Visual Preview"}</span>
                  <a
                    href={gimg.data_url}
                    download="demandflow-preview.png"
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-700 bg-navy-900 px-2 py-1 text-[10px] text-blue-300 hover:border-blue-500"
                  >
                    <Download className="h-3 w-3" />
                    Save PNG
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}

        {structured?.product_cards && structured.product_cards.length > 0 && (
          <ProductCards
            cards={structured.product_cards}
            savedProductNames={savedProductNames}
            onQuickPrompt={onSelectFollowUp}
            onSaveProduct={onSaveProduct}
          />
        )}

        {structured?.competitor_cards && structured.competitor_cards.length > 0 && (
          <CompetitorCards cards={structured.competitor_cards} />
        )}

        {structured?.supplier_cards && structured.supplier_cards.length > 0 && (
          <SupplierCards
            cards={structured.supplier_cards}
            savedSupplierNames={savedSupplierNames}
            onSaveSupplier={onSaveSupplier}
            onQuickPrompt={onSelectFollowUp}
            onNavigatePath={onNavigatePath}
          />
        )}

        {structured?.kpis && structured.kpis.length > 0 && (
          <FinancialSummaryCard kpis={structured.kpis} />
        )}

        {structured?.tables && structured.tables.length > 0 && (
          <ChatTables tables={structured.tables} />
        )}

        {structured?.charts && structured.charts.length > 0 && (
          <ChatCharts charts={structured.charts} />
        )}

        {structured?.citations && structured.citations.length > 0 && (
          <CitationList citations={structured.citations} />
        )}

        {structured?.warning && (
          <div className="mt-3 rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200/90">
            {structured.warning}
          </div>
        )}

        {/* Contextual Follow-Up Chips */}
        {isLastAssistant && followUps.length > 0 && onSelectFollowUp && (
          <div className="mt-4 border-t border-slate-800/60 pt-3">
            <div className="mb-2 text-[11px] font-medium text-slate-400">
              Suggested follow-ups:
            </div>
            <div className="flex flex-wrap gap-2">
              {followUps.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={disabled}
                  onClick={() => onSelectFollowUp(q)}
                  className="rounded-xl border border-slate-700/80 bg-navy-950/80 px-3 py-1.5 text-xs text-slate-200 transition hover:border-blue-500/50 hover:bg-blue-500/10 hover:text-white disabled:opacity-50"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/70 pt-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-slate-400 transition hover:bg-slate-800 hover:text-slate-100"
            >
              {copied ? (
                <Check className="h-3.5 w-3.5 text-emerald-400" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              {copied ? "Copied" : "Copy"}
            </button>
            {isLastAssistant && onRetry && (
              <button
                type="button"
                onClick={onRetry}
                disabled={disabled}
                className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-slate-400 transition hover:bg-slate-800 hover:text-slate-100 disabled:opacity-50"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Regenerate
              </button>
            )}
            {onSaveReport && (
              <button
                type="button"
                onClick={() => {
                  onSaveReport(message);
                  setSavedReport(true);
                  setTimeout(() => setSavedReport(false), 2000);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-slate-400 transition hover:bg-slate-800 hover:text-blue-300"
              >
                {savedReport ? (
                  <Check className="h-3.5 w-3.5 text-emerald-400" />
                ) : (
                  <FilePlus2 className="h-3.5 w-3.5" />
                )}
                {savedReport ? "Saved Report" : "Save Report"}
              </button>
            )}
          </div>

          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setFeedback(feedback === "up" ? null : "up")}
              className={`rounded-lg p-1.5 transition ${
                feedback === "up"
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "text-slate-500 hover:bg-slate-800 hover:text-slate-200"
              }`}
              title="Helpful response"
            >
              <ThumbsUp className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setFeedback(feedback === "down" ? null : "down")}
              className={`rounded-lg p-1.5 transition ${
                feedback === "down"
                  ? "bg-rose-500/20 text-rose-300"
                  : "text-slate-500 hover:bg-slate-800 hover:text-slate-200"
              }`}
              title="Needs improvement"
            >
              <ThumbsDown className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
