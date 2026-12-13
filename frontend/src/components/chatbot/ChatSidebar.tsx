import React, { useState } from "react";
import {
  ArrowLeft,
  Bookmark,
  Check,
  FileText,
  MessageSquare,
  Pencil,
  Plus,
  Search,
  Settings,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import type {
  ConversationSummary,
  ResearchReportItem,
  SavedProductItem,
  SavedSupplierItem,
} from "../../types/assistant";
import type { User } from "../../types/business";
import { parseUtcDate } from "../../utils/date";

type SidebarTab = "chats" | "saved" | "reports";

interface ChatSidebarProps {
  conversations: ConversationSummary[];
  savedProducts: SavedProductItem[];
  savedSuppliers: SavedSupplierItem[];
  researchReports: ResearchReportItem[];
  activeConversationId: number | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onSelectConversation: (id: number) => void;
  onNewChat: () => void;
  onRenameConversation: (id: number, title: string) => void;
  onDeleteConversation: (id: number) => void;
  onDeleteSavedProduct: (id: number) => void;
  onDeleteSavedSupplier: (id: number) => void;
  onAskAboutSavedProduct: (productName: string) => void;
  onOpenReport: (report: ResearchReportItem) => void;
  onDeleteReport: (id: number) => void;
  onOpenSettings: () => void;
  onReturnToDashboard: () => void;
  user: User;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const ChatSidebar: React.FC<ChatSidebarProps> = ({
  conversations,
  savedProducts,
  savedSuppliers,
  researchReports,
  activeConversationId,
  searchQuery,
  onSearchChange,
  onSelectConversation,
  onNewChat,
  onRenameConversation,
  onDeleteConversation,
  onDeleteSavedProduct,
  onDeleteSavedSupplier,
  onAskAboutSavedProduct,
  onOpenReport,
  onDeleteReport,
  onOpenSettings,
  onReturnToDashboard,
  user,
  mobileOpen,
  onCloseMobile,
}) => {
  const [sidebarTab, setSidebarTab] = useState<SidebarTab>("chats");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");

  const startEditing = (conv: ConversationSummary, e: React.MouseEvent) => {
    e.stopPropagation();
    setEditingId(conv.id);
    setEditTitle(conv.title);
  };

  const commitRename = (id: number) => {
    const trimmed = editTitle.trim();
    if (trimmed) {
      onRenameConversation(id, trimmed);
    }
    setEditingId(null);
  };

  const content = (
    <aside className="flex h-full w-72 flex-col border-r border-slate-800/90 bg-navy-900/95">
      {/* Brand Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 px-4 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-blue-500/20">
            <Sparkles className="h-4 w-4 text-white" />
          </div>
          <div>
            <div className="text-sm font-bold text-white">DemandFlow AI</div>
            <div className="text-[11px] text-slate-400">Universal BI Assistant</div>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* New Chat & Navigation Tabs */}
      <div className="space-y-2.5 p-3">
        <button
          type="button"
          onClick={() => {
            setSidebarTab("chats");
            onNewChat();
            onCloseMobile();
          }}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-3 py-2.5 text-sm font-semibold text-white shadow-md shadow-blue-600/20 transition hover:brightness-110"
        >
          <Plus className="h-4 w-4" />
          New Chat
        </button>

        <div className="grid grid-cols-3 gap-1 rounded-xl border border-slate-800 bg-navy-950/70 p-1 text-[11px] font-medium">
          <button
            type="button"
            onClick={() => setSidebarTab("chats")}
            className={`flex items-center justify-center gap-1 rounded-lg py-1.5 transition ${
              sidebarTab === "chats" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            <MessageSquare className="h-3 w-3" />
            Chats
          </button>
          <button
            type="button"
            onClick={() => setSidebarTab("saved")}
            className={`flex items-center justify-center gap-1 rounded-lg py-1.5 transition ${
              sidebarTab === "saved" ? "bg-slate-800 text-white" : "text-slate-400 hover:text-white"
            }`}
          >
            <Bookmark className="h-3 w-3" />
            Saved ({savedProducts.length + savedSuppliers.length})
          </button>
          <button
            type="button"
            onClick={() => setSidebarTab("reports")}
            className={`flex items-center justify-center gap-1 rounded-lg py-1.5 transition ${
              sidebarTab === "reports"
                ? "bg-slate-800 text-white"
                : "text-slate-400 hover:text-white"
            }`}
          >
            <FileText className="h-3 w-3" />
            Reports ({researchReports.length})
          </button>
        </div>

        {sidebarTab === "chats" && (
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search conversations..."
              className="w-full rounded-xl border border-slate-800 bg-navy-950/80 py-2 pl-9 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-blue-500/60 focus:outline-none"
            />
          </div>
        )}
      </div>

      {/* Scrollable Section */}
      {sidebarTab === "chats" && (
        <>
          <div className="px-4 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Recent Conversations
          </div>
          <div className="flex-1 space-y-1 overflow-y-auto px-2 py-1">
            {conversations.length === 0 ? (
              <div className="px-3 py-6 text-center text-xs text-slate-500">
                No conversations yet. Ask any business or market research question.
              </div>
            ) : (
              conversations.map((conv) => {
                const isActive = conv.id === activeConversationId;
                const isEditing = editingId === conv.id;

                return (
                  <div
                    key={conv.id}
                    onClick={() => {
                      if (!isEditing) {
                        onSelectConversation(conv.id);
                        onCloseMobile();
                      }
                    }}
                    className={`group flex cursor-pointer items-center justify-between rounded-xl px-3 py-2.5 text-xs transition ${
                      isActive
                        ? "border border-blue-500/35 bg-blue-500/15 text-white"
                        : "border border-transparent text-slate-300 hover:bg-slate-800/60 hover:text-white"
                    }`}
                  >
                    <div className="flex min-w-0 flex-1 items-center gap-2.5">
                      <MessageSquare
                        className={`h-3.5 w-3.5 shrink-0 ${
                          isActive ? "text-blue-400" : "text-slate-500"
                        }`}
                      />
                      {isEditing ? (
                        <input
                          type="text"
                          value={editTitle}
                          onChange={(e) => setEditTitle(e.target.value)}
                          onClick={(e) => e.stopPropagation()}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") commitRename(conv.id);
                            if (e.key === "Escape") setEditingId(null);
                          }}
                          autoFocus
                          className="w-full rounded border border-blue-500 bg-navy-950 px-1.5 py-0.5 text-xs text-white focus:outline-none"
                        />
                      ) : (
                        <div className="min-w-0 flex-1">
                          <div className="truncate font-medium">{conv.title}</div>
                          <div className="truncate text-[10px] text-slate-500">
                            {parseUtcDate(conv.updated_at).toLocaleDateString()}
                          </div>
                        </div>
                      )}
                    </div>

                    <div className="ml-1 flex items-center gap-1 opacity-100 sm:opacity-0 sm:group-hover:opacity-100">
                      {isEditing ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            commitRename(conv.id);
                          }}
                          className="rounded p-1 text-emerald-400 hover:bg-slate-700"
                          title="Save"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={(e) => startEditing(conv, e)}
                            className="rounded p-1 text-slate-400 hover:bg-slate-700 hover:text-white"
                            title="Rename"
                          >
                            <Pencil className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onDeleteConversation(conv.id);
                            }}
                            className="rounded p-1 text-slate-400 hover:bg-rose-500/20 hover:text-rose-300"
                            title="Delete"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </>
      )}

      {sidebarTab === "saved" && (
        <>
          <div className="px-4 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Saved Products
          </div>
          <div className="flex-1 space-y-2 overflow-y-auto px-2 py-1">
            {savedProducts.length === 0 ? (
              <div className="px-3 py-6 text-center text-xs text-slate-500">
                No saved products yet. Click &ldquo;Save&rdquo; on any product opportunity card.
              </div>
            ) : (
              savedProducts.map((p) => (
                <div
                  key={p.id}
                  onClick={() => {
                    onAskAboutSavedProduct(p.name);
                    onCloseMobile();
                  }}
                  className="group cursor-pointer rounded-xl border border-slate-800/80 bg-navy-950/60 p-2.5 text-xs transition hover:border-blue-500/40"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-slate-100">{p.name}</div>
                      <div className="text-[10px] text-slate-400">
                        {p.category} • Score {p.opportunity_score}/100
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteSavedProduct(p.id);
                      }}
                      className="rounded p-1 text-slate-500 hover:bg-rose-500/20 hover:text-rose-300"
                      title="Remove saved product"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))
            )}

            <div className="px-2 pt-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Saved Suppliers ({savedSuppliers.length})
            </div>
            {savedSuppliers.length === 0 ? (
              <div className="px-3 py-3 text-center text-xs text-slate-500">
                No saved suppliers yet. Click &ldquo;Save&rdquo; on any supplier card.
              </div>
            ) : (
              savedSuppliers.map((sup) => (
                <div
                  key={`sup-${sup.id}`}
                  onClick={() => {
                    onAskAboutSavedProduct(sup.product);
                    onCloseMobile();
                  }}
                  className="group cursor-pointer rounded-xl border border-slate-800/80 bg-navy-950/60 p-2.5 text-xs transition hover:border-emerald-500/40"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-emerald-200">{sup.supplier_name}</div>
                      <div className="truncate text-[10px] text-slate-400">
                        {sup.location || "India"} • {sup.listed_price || "Ask quote"}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteSavedSupplier(sup.id);
                      }}
                      className="rounded p-1 text-slate-500 hover:bg-rose-500/20 hover:text-rose-300"
                      title="Remove saved supplier"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </>
      )}

      {sidebarTab === "reports" && (
        <>
          <div className="px-4 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            Research Reports
          </div>
          <div className="flex-1 space-y-2 overflow-y-auto px-2 py-1">
            {researchReports.length === 0 ? (
              <div className="px-3 py-6 text-center text-xs text-slate-500">
                No saved reports yet. Click &ldquo;Save Report&rdquo; on any AI response.
              </div>
            ) : (
              researchReports.map((rep) => (
                <div
                  key={rep.id}
                  onClick={() => {
                    onOpenReport(rep);
                    onCloseMobile();
                  }}
                  className="group cursor-pointer rounded-xl border border-slate-800/80 bg-navy-950/60 p-2.5 text-xs transition hover:border-violet-500/40"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate font-semibold text-slate-100">{rep.title}</div>
                      <div className="text-[10px] text-slate-400">
                        {parseUtcDate(rep.created_at).toLocaleDateString()} • {rep.sources.length} source(s)
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteReport(rep.id);
                      }}
                      className="rounded p-1 text-slate-500 hover:bg-rose-500/20 hover:text-rose-300"
                      title="Delete report"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </>
      )}

      {/* Footer: Settings, User Profile & Return to Dashboard */}
      <div className="space-y-2 border-t border-slate-800/80 p-3">
        <div className="flex items-center justify-between gap-2 rounded-xl bg-navy-950/70 px-3 py-2">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-500/20 text-xs font-bold text-blue-300">
              {user.full_name.slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold text-slate-200">{user.full_name}</div>
              <div className="truncate text-[10px] capitalize text-slate-400">{user.role}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onOpenSettings}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-white"
            title="Assistant settings"
          >
            <Settings className="h-4 w-4" />
          </button>
        </div>

        <button
          type="button"
          onClick={onReturnToDashboard}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-800 bg-navy-950/80 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-700 hover:bg-slate-800 hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Return to Dashboard
        </button>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden h-full lg:block">{content}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 h-full">{content}</div>
        </div>
      )}
    </>
  );
};
