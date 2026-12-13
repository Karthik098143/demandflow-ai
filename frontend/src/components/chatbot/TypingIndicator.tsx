import React from "react";
import { Sparkles } from "lucide-react";

interface TypingIndicatorProps {
  stage?: string;
}

export const TypingIndicator: React.FC<TypingIndicatorProps> = ({
  stage = "Analyzing business data",
}) => {
  return (
    <div className="flex items-start gap-3">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-lg shadow-blue-500/20">
        <Sparkles className="h-4 w-4 animate-pulse" />
      </div>
      <div className="rounded-2xl border border-slate-800 bg-navy-900/90 px-4 py-3 shadow-sm">
        <div className="flex items-center gap-2.5 text-xs text-slate-300">
          <span>{stage}</span>
          <span className="flex items-center gap-1">
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-blue-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-violet-400" />
            <span className="typing-dot h-1.5 w-1.5 rounded-full bg-blue-400" />
          </span>
        </div>
      </div>
    </div>
  );
};
