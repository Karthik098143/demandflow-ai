import React from "react";
import { ExternalLink, ShieldAlert, Star, Store, ThumbsUp } from "lucide-react";
import type { CompetitorCardItem } from "../../types/assistant";

interface CompetitorCardsProps {
  cards: CompetitorCardItem[];
}

export const CompetitorCards: React.FC<CompetitorCardsProps> = ({ cards }) => {
  if (!cards || cards.length === 0) return null;

  return (
    <div className="mt-4 space-y-3">
      <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-violet-300">
        <Store className="h-3.5 w-3.5" />
        Live Retail &amp; Marketplace Competitors ({cards.length})
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {cards.map((c, idx) => (
          <div
            key={`${c.listing_url}-${idx}`}
            className="flex flex-col justify-between rounded-xl border border-slate-800/90 bg-navy-950/85 p-4 shadow-md"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-blue-300">
                    {c.source_name}
                  </span>
                  <h4 className="mt-0.5 truncate text-sm font-bold text-white">
                    {c.competitor_name}
                  </h4>
                </div>
                <span className="shrink-0 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-1 text-xs font-bold text-emerald-300">
                  {c.listed_price}
                </span>
              </div>

              <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-slate-300">
                {c.product}
              </p>

              {c.customer_feedback && (
                <div className="mt-2 flex items-center gap-1.5 text-[11px] text-amber-300">
                  <Star className="h-3.5 w-3.5 shrink-0 fill-amber-400/30 text-amber-400" />
                  <span>{c.customer_feedback}</span>
                </div>
              )}

              {c.features && c.features.length > 0 && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {c.features.slice(0, 4).map((feat, i) => (
                    <span
                      key={i}
                      className="rounded-md border border-slate-800 bg-navy-900 px-2 py-0.5 text-[10px] text-slate-300"
                    >
                      {feat}
                    </span>
                  ))}
                </div>
              )}

              <div className="mt-3 space-y-1.5 text-[11px]">
                {c.advantages && c.advantages.length > 0 && (
                  <div className="flex items-start gap-1.5 text-emerald-300/90">
                    <ThumbsUp className="mt-0.5 h-3 w-3 shrink-0" />
                    <span>{c.advantages[0]}</span>
                  </div>
                )}
                {c.weaknesses && c.weaknesses.length > 0 && (
                  <div className="flex items-start gap-1.5 text-amber-300/90">
                    <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0" />
                    <span>{c.weaknesses[0]}</span>
                  </div>
                )}
              </div>
            </div>

            <div className="mt-3 flex items-center justify-between border-t border-slate-800/70 pt-2.5">
              <a
                href={c.listing_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 text-[11px] font-medium text-blue-300 hover:text-blue-200"
              >
                View Listing
                <ExternalLink className="h-3 w-3" />
              </a>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
