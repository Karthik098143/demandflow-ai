import React from "react";
import { Cpu, ShieldCheck, Sliders, X } from "lucide-react";
import type { AssistantStatus } from "../../types/assistant";
import type { User } from "../../types/business";

interface CopilotSettingsModalProps {
  open: boolean;
  onClose: () => void;
  user: User;
  assistantStatus: AssistantStatus | null;
  streamingEnabled: boolean;
  onToggleStreaming: (enabled: boolean) => void;
}

export const CopilotSettingsModal: React.FC<CopilotSettingsModalProps> = ({
  open,
  onClose,
  user,
  assistantStatus,
  streamingEnabled,
  onToggleStreaming,
}) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
        <div className="mb-5 flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2.5">
            <Sliders className="h-5 w-5 text-blue-400" />
            <h3 className="text-base font-bold text-white">Copilot &amp; Assistant Settings</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 text-xs sm:text-sm">
          <div className="rounded-xl border border-slate-800 bg-navy-950/80 p-4">
            <div className="mb-2 flex items-center gap-2 font-semibold text-blue-300">
              <Cpu className="h-4 w-4" />
              AI Engine &amp; Connected Tools
            </div>
            <div className="space-y-1.5 text-xs text-slate-300">
              <div>
                <strong>Status:</strong>{" "}
                {assistantStatus?.gemini_configured
                  ? `Connected (${assistantStatus.gemini_model})`
                  : "Verified Local BI Mode"}
              </div>
              <div>
                <strong>Active Tools:</strong> {assistantStatus?.tools_count ?? 37} verified
                SQL/ML/Multimodal Research tools
              </div>
              <div>
                <strong>Role &amp; Permissions:</strong>{" "}
                <span className="capitalize">{user.role}</span> (Read-Only BI Access)
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-navy-950/80 p-4">
            <div>
              <div className="font-semibold text-white">Real-Time SSE Streaming</div>
              <div className="text-xs text-slate-400">
                Stream backend research progress stages and incremental text tokens
              </div>
            </div>
            <button
              type="button"
              onClick={() => onToggleStreaming(!streamingEnabled)}
              className={`relative h-6 w-11 rounded-full transition ${
                streamingEnabled ? "bg-blue-600" : "bg-slate-700"
              }`}
              aria-label="Toggle streaming"
            >
              <span
                className={`absolute top-0.5 h-5 w-5 rounded-full bg-white transition ${
                  streamingEnabled ? "left-5" : "left-0.5"
                }`}
              />
            </button>
          </div>

          <div className="rounded-xl border border-slate-800 bg-navy-950/80 p-4">
            <div className="mb-1.5 flex items-center gap-2 font-semibold text-emerald-300">
              <ShieldCheck className="h-4 w-4" />
              Signed-In Account
            </div>
            <div className="text-xs text-slate-300">
              <div>{user.full_name}</div>
              <div className="text-slate-400">{user.email}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
