import React, { useState } from "react";
import { Award, Bookmark, BookmarkCheck, ChevronDown, ChevronUp, ShieldAlert, TrendingUp } from "lucide-react";
import type { ProductOpportunityCard } from "../../types/assistant";

interface ProductCardsProps {
  cards: ProductOpportunityCard[];
  savedProductNames?: Set<string>;
  onQuickPrompt?: (prompt: string) => void;
  onSaveProduct?: (card: ProductOpportunityCard) => void;
}

export const ProductCards: React.FC<ProductCardsProps> = ({
  cards,
  savedProductNames,
  onQuickPrompt,
  onSaveProduct,
}) => {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);
  const [showAll, setShowAll] = useState(false);

  if (!cards || cards.length === 0) return null;

  const visibleCards = !showAll && cards.length > 2 ? cards.slice(0, 2) : cards;

  return (
    <div className="mt-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="text-xs font-semibold uppercase tracking-wider text-blue-300">
          Top Product Opportunities ({cards.length})
        </div>
        {cards.length > 2 && (
          <button
            type="button"
            onClick={() => setShowAll((prev) => !prev)}
            className="rounded-full border border-slate-700/80 bg-navy-900 px-2.5 py-0.5 text-[11px] font-medium text-blue-300 transition hover:border-blue-500/50 hover:text-white"
          >
            {showAll ? "Show fewer" : `Show all ${cards.length}`}
          </button>
        )}
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {visibleCards.map((card, idx) => {
          const isOpen = expandedIdx === idx;
          const isSaved = savedProductNames?.has(card.name) ?? false;
          const scoreColor =
            card.opportunity_score >= 78
              ? "text-emerald-300 border-emerald-500/30 bg-emerald-500/15"
              : card.opportunity_score >= 62
              ? "text-blue-300 border-blue-500/30 bg-blue-500/15"
              : "text-amber-300 border-amber-500/30 bg-amber-500/15";

          return (
            <div
              key={`${card.name}-${idx}`}
              className="flex flex-col justify-between rounded-xl border border-slate-800/90 bg-navy-950/85 p-4 shadow-md"
            >
              <div>
                {card.image_url && (
                  <div className="mb-3 overflow-hidden rounded-lg border border-slate-800 bg-navy-900/70">
                    <img
                      src={card.image_url}
                      alt={card.name}
                      className="h-32 w-full object-cover"
                    />
                  </div>
                )}
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-violet-300">
                      {card.category}
                    </span>
                    <h4 className="mt-0.5 text-sm font-bold text-white">{card.name}</h4>
                  </div>
                  <span className={`shrink-0 rounded-full border px-2.5 py-1 text-xs font-bold ${scoreColor}`}>
                    {card.opportunity_score}/100
                  </span>
                </div>

                {/* Score progress bar */}
                <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-blue-500 to-emerald-400"
                    style={{ width: `${Math.min(100, Math.max(0, card.opportunity_score))}%` }}
                  />
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-lg bg-navy-900/70 p-2">
                    <div className="text-[10px] text-slate-500">Wholesale</div>
                    <div className="font-semibold text-slate-200">{card.wholesale_price_range}</div>
                  </div>
                  <div className="rounded-lg bg-navy-900/70 p-2">
                    <div className="text-[10px] text-slate-500">Selling Price</div>
                    <div className="font-semibold text-emerald-300">{card.selling_price_range}</div>
                  </div>
                  <div className="rounded-lg bg-navy-900/70 p-2">
                    <div className="text-[10px] text-slate-500">Est. Margin</div>
                    <div className="font-semibold text-blue-300">{card.margin_potential}</div>
                  </div>
                  <div className="rounded-lg bg-navy-900/70 p-2">
                    <div className="text-[10px] text-slate-500">Min Investment</div>
                    <div className="font-semibold text-slate-200">{card.investment_required}</div>
                  </div>
                </div>

                <div className="mt-2.5 space-y-1 text-xs text-slate-400">
                  <div className="flex items-start gap-1.5">
                    <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-400" />
                    <span>{card.estimated_demand}</span>
                  </div>
                  <div className="flex items-start gap-1.5">
                    <Award className="mt-0.5 h-3.5 w-3.5 shrink-0 text-violet-400" />
                    <span>
                      Competition: <strong className="text-slate-200">{card.competition}</strong> •
                      Confidence: <strong className="text-slate-200">{card.confidence}</strong>
                    </span>
                  </div>
                  <div className="flex items-start gap-1.5">
                    <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                    <span>Risk: {card.risk_level}</span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => setExpandedIdx(isOpen ? null : idx)}
                  className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-medium text-blue-300 hover:text-blue-200"
                >
                  {isOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                  {isOpen ? "Hide score breakdown" : "Explain score & sourcing"}
                </button>

                {isOpen && (
                  <div className="mt-2 space-y-1.5 rounded-lg border border-slate-800 bg-navy-900/90 p-2.5 text-[11px] text-slate-300">
                    {card.target_customers && (
                      <div>
                        <strong>Target Customers:</strong> {card.target_customers}
                      </div>
                    )}
                    {card.trend_signal && (
                      <div>
                        <strong>Search / Trend Signal:</strong> {card.trend_signal}
                      </div>
                    )}
                    <div>
                      <strong>Sourcing:</strong> {card.sourcing_difficulty}
                    </div>
                    <div>
                      <strong>Evidence:</strong> {card.market_evidence}
                    </div>
                    {card.advantages && card.advantages.length > 0 && (
                      <div>
                        <strong className="text-emerald-300">Advantages:</strong>{" "}
                        {card.advantages.join(" • ")}
                      </div>
                    )}
                    {card.disadvantages && card.disadvantages.length > 0 && (
                      <div>
                        <strong className="text-amber-300">Disadvantages:</strong>{" "}
                        {card.disadvantages.join(" • ")}
                      </div>
                    )}
                    {Object.keys(card.score_breakdown || {}).length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {Object.entries(card.score_breakdown).map(([k, v]) => (
                          <span
                            key={k}
                            className="rounded border border-slate-700 bg-navy-950 px-1.5 py-0.5 font-mono text-[10px] text-slate-300"
                          >
                            {k}: {v}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-800/70 pt-2.5">
                {onQuickPrompt && (
                  <>
                    <button
                      type="button"
                      onClick={() => onQuickPrompt(`Research ${card.name} market report`)}
                      className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-emerald-500/50 hover:text-white"
                    >
                      Research Report
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPrompt(`Find suppliers for ${card.name}`)}
                      className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-blue-500/50 hover:text-white"
                    >
                      Find Suppliers
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPrompt(`Create a marketing plan for ${card.name}`)}
                      className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-violet-500/50 hover:text-white"
                    >
                      Marketing Plan
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickPrompt(`Generate a studio product visual preview for ${card.name}`)}
                      className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-cyan-500/50 hover:text-white"
                    >
                      Generate Image
                    </button>
                  </>
                )}
                {onSaveProduct && (
                  <button
                    type="button"
                    onClick={() => onSaveProduct(card)}
                    disabled={isSaved}
                    className={`ml-auto inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition ${
                      isSaved
                        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                        : "border-slate-700 bg-navy-900 text-slate-200 hover:border-emerald-500/50 hover:text-emerald-200"
                    }`}
                  >
                    {isSaved ? <BookmarkCheck className="h-3 w-3" /> : <Bookmark className="h-3 w-3" />}
                    {isSaved ? "Saved" : "Save"}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
