import React from "react";
import { Calculator } from "lucide-react";
import type { FinancialKpiItem } from "../../types/assistant";

interface FinancialSummaryCardProps {
  kpis: FinancialKpiItem[];
}

const TONE_CLASSES: Record<string, string> = {
  blue: "border-blue-500/30 bg-blue-500/10 text-blue-200",
  emerald: "border-emerald-500/30 bg-emerald-500/10 text-emerald-200",
  violet: "border-violet-500/30 bg-violet-500/10 text-violet-200",
  amber: "border-amber-500/30 bg-amber-500/10 text-amber-200",
  rose: "border-rose-500/30 bg-rose-500/10 text-rose-200",
  slate: "border-slate-700/80 bg-navy-950/80 text-slate-200",
};

export const FinancialSummaryCard: React.FC<FinancialSummaryCardProps> = ({ kpis }) => {
  if (!kpis || kpis.length === 0) return null;
  const isDashboard = kpis.some((k) => k.label === "Total Revenue");

  return (
    <div className="mt-4 rounded-xl border border-slate-800/90 bg-navy-950/80 p-3.5 shadow-md">
      <div className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-blue-300">
        <Calculator className="h-3.5 w-3.5" />
        {isDashboard ? "Executive Business Dashboard KPIs" : "Financial & Profitability Summary"}
      </div>
      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {kpis.map((item, idx) => {
          const toneStyle = TONE_CLASSES[item.tone || "slate"] || TONE_CLASSES.slate;
          return (
            <div
              key={`${item.label}-${idx}`}
              className={`rounded-lg border p-2.5 ${toneStyle}`}
            >
              <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                {item.label}
              </div>
              <div className="mt-0.5 truncate text-sm font-bold">{item.value}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
