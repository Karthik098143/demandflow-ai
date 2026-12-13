import React from "react";
import {
  BarChart3,
  Calendar,
  Globe,
  IndianRupee,
  PackageCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";

interface SuggestedQuestionsProps {
  onSelect: (question: string) => void;
  disabled?: boolean;
}

const EXAMPLE_PROMPTS = [
  {
    title: "Business Overview",
    question: "Analyze my business sales.",
    icon: BarChart3,
    accent: "from-blue-500/25 to-cyan-500/10 text-blue-300 border-blue-500/30",
  },
  {
    title: "Trending in India",
    question: "Find trending products in India.",
    icon: Globe,
    accent: "from-emerald-500/25 to-teal-500/10 text-emerald-300 border-emerald-500/30",
  },
  {
    title: "Smart Restocking",
    question: "Which products should I reorder?",
    icon: PackageCheck,
    accent: "from-amber-500/25 to-orange-500/10 text-amber-300 border-amber-500/30",
  },
  {
    title: "ML Demand Forecast",
    question: "Predict next month's demand for rice.",
    icon: TrendingUp,
    accent: "from-violet-500/25 to-purple-500/10 text-violet-300 border-violet-500/30",
  },
  {
    title: "Seasonal Opportunities",
    question: "Find profitable Diwali products.",
    icon: Calendar,
    accent: "from-pink-500/25 to-rose-500/10 text-pink-300 border-pink-500/30",
  },
  {
    title: "Profitable Under ₹1 Lakh",
    question: "Find profitable products in India under ₹1 lakh.",
    icon: IndianRupee,
    accent: "from-cyan-500/25 to-blue-500/10 text-cyan-300 border-cyan-500/30",
  },
];

const CAPABILITY_PILLS = [
  "Real-Time Sales & Stock SQL",
  "XGBoost Demand Forecasting",
  "Live India Market Trends",
  "ROI & Break-Even Calculator",
];

export const SuggestedQuestions: React.FC<SuggestedQuestionsProps> = ({ onSelect, disabled }) => {
  return (
    <div className="animate-fade-in-up mx-auto flex max-w-4xl flex-col items-center justify-center px-4 py-8 sm:py-12">
      <div className="relative mb-5 flex h-16 w-16 items-center justify-center">
        <div className="absolute inset-0 rounded-2xl bg-gradient-to-tr from-blue-500/40 via-violet-500/35 to-emerald-400/30 blur-xl" />
        <div className="relative flex h-16 w-16 items-center justify-center rounded-2xl border border-white/10 bg-gradient-to-br from-blue-500 to-violet-600 shadow-2xl shadow-blue-500/30">
          <Sparkles className="h-8 w-8 text-white" />
        </div>
      </div>

      <h1 className="bg-gradient-to-r from-white via-blue-100 to-violet-200 bg-clip-text text-center text-2xl font-bold tracking-tight text-transparent sm:text-3xl">
        DemandFlow Copilot
      </h1>
      <p className="mt-2.5 max-w-xl text-center text-sm leading-relaxed text-slate-400">
        Your intelligent wholesale business assistant for sales analytics, ML forecasting, smart
        restocking, and live market research.
      </p>

      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        {CAPABILITY_PILLS.map((pill) => (
          <span
            key={pill}
            className="rounded-full border border-slate-800 bg-navy-900/80 px-3 py-1 text-[11px] font-medium text-slate-300"
          >
            {pill}
          </span>
        ))}
      </div>

      <div className="mt-8 grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {EXAMPLE_PROMPTS.map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.title}
              type="button"
              disabled={disabled}
              onClick={() => onSelect(item.question)}
              className="group flex flex-col justify-between rounded-2xl border border-slate-800/90 bg-navy-900/75 p-4 text-left backdrop-blur-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-blue-500/50 hover:bg-navy-800/90 hover:shadow-lg hover:shadow-blue-500/10 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <div className="flex items-center gap-3">
                <div
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border bg-gradient-to-br ${item.accent}`}
                >
                  <Icon className="h-4 w-4" />
                </div>
                <div className="text-sm font-semibold text-slate-100 group-hover:text-white">
                  {item.title}
                </div>
              </div>
              <div className="mt-2.5 text-xs leading-relaxed text-slate-400 group-hover:text-slate-300">
                &ldquo;{item.question}&rdquo;
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
