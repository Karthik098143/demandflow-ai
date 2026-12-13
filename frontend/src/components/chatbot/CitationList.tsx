import React, { useState } from "react";
import { ChevronDown, ChevronUp, ExternalLink, Globe } from "lucide-react";
import type { CitationItem } from "../../types/assistant";

interface CitationListProps {
  citations: CitationItem[];
}

export const CitationList: React.FC<CitationListProps> = ({ citations }) => {
  const [showAll, setShowAll] = useState(false);

  if (!citations || citations.length === 0) return null;

  const visibleCitations = !showAll && citations.length > 4 ? citations.slice(0, 4) : citations;

  return (
    <div className="mt-4 rounded-xl border border-slate-800/90 bg-navy-950/75 p-3.5">
      <div className="mb-2.5 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-300">
          <Globe className="h-3.5 w-3.5" />
          External Research Sources &amp; Links ({citations.length})
        </div>
        {citations.length > 4 && (
          <button
            type="button"
            onClick={() => setShowAll((prev) => !prev)}
            className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-navy-900 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300 hover:border-emerald-500/50"
          >
            {showAll ? (
              <>
                Show fewer <ChevronUp className="h-3 w-3" />
              </>
            ) : (
              <>
                Show all {citations.length} <ChevronDown className="h-3 w-3" />
              </>
            )}
          </button>
        )}
      </div>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {visibleCitations.map((cit, idx) => (
          <a
            key={`${cit.url}-${idx}`}
            href={cit.url}
            target="_blank"
            rel="noopener noreferrer"
            className="group block rounded-lg border border-slate-800 bg-navy-900/70 p-2.5 transition hover:border-emerald-500/40 hover:bg-navy-900"
          >
            <div className="flex items-start justify-between gap-2">
              <span className="line-clamp-1 text-xs font-semibold text-slate-100 group-hover:text-emerald-300">
                {cit.title}
              </span>
              <ExternalLink className="h-3 w-3 shrink-0 text-slate-500 group-hover:text-emerald-300" />
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[10px] text-slate-400">
              <span className="font-medium text-blue-300">{cit.source_name}</span>
              {cit.geographic_coverage && (
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[9px] text-slate-300">
                  {cit.geographic_coverage}
                </span>
              )}
              {cit.data_period && <span>• Period: {cit.data_period}</span>}
              {cit.published_at && <span>• Published: {cit.published_at.slice(0, 16)}</span>}
              <span>• Retrieved: {cit.retrieved_at}</span>
            </div>
            {cit.findings && (
              <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-slate-400">
                {cit.findings}
              </p>
            )}
          </a>
        ))}
      </div>
    </div>
  );
};
