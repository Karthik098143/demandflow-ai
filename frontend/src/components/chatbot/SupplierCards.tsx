import React from "react";
import {
  ArrowUpRight,
  BadgeCheck,
  Bookmark,
  BookmarkCheck,
  Building2,
  ExternalLink,
  Globe,
  MapPin,
  Package,
  Phone,
  Truck,
} from "lucide-react";
import type { SupplierCardItem } from "../../types/assistant";

interface SupplierCardsProps {
  cards: SupplierCardItem[];
  savedSupplierNames?: Set<string>;
  onSaveSupplier?: (supplier: SupplierCardItem) => void;
  onQuickPrompt?: (prompt: string) => void;
  onNavigatePath?: (path: string) => void;
}

function normalizeWebsiteUrl(raw?: string | null): string | null {
  const val = (raw || "").trim();
  if (!val) return null;
  if (/^https?:\/\//i.test(val)) return val;
  if (/^www\./i.test(val)) return `https://${val}`;
  return null;
}

export const SupplierCards: React.FC<SupplierCardsProps> = ({
  cards,
  savedSupplierNames,
  onSaveSupplier,
  onQuickPrompt,
  onNavigatePath,
}) => {
  if (!cards || cards.length === 0) return null;

  return (
    <div className="mt-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-300">
          <Building2 className="h-3.5 w-3.5" />
          Wholesale Suppliers &amp; Manufacturers ({cards.length})
        </div>
        {onQuickPrompt && cards.length >= 2 && (
          <button
            type="button"
            onClick={() => onQuickPrompt("Compare these manufacturers.")}
            className="rounded-lg border border-blue-500/40 bg-blue-500/15 px-2.5 py-1 text-[11px] font-medium text-blue-200 hover:bg-blue-500/25"
          >
            Compare All Suppliers
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {cards.map((s, idx) => {
          const isSaved = savedSupplierNames?.has(s.supplier_name) ?? false;
          const isVerified =
            s.verification_status.toLowerCase().includes("verified") ||
            s.verification_status.toLowerCase().includes("internal");

          return (
            <div
              key={`${s.supplier_name}-${idx}`}
              className="flex flex-col justify-between rounded-xl border border-slate-800/90 bg-navy-950/85 p-4 shadow-md"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                      {s.source_name}
                    </span>
                    <h4 className="mt-0.5 truncate text-sm font-bold text-white">
                      {s.supplier_name}
                    </h4>
                  </div>
                  <span
                    className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                      isVerified
                        ? "border-emerald-500/35 bg-emerald-500/15 text-emerald-300"
                        : "border-slate-700 bg-slate-800/80 text-slate-300"
                    }`}
                  >
                    {isVerified && <BadgeCheck className="h-3 w-3" />}
                    {isVerified ? "Verified" : "Listed"}
                  </span>
                </div>

                <p className="mt-1 line-clamp-2 text-xs text-slate-300">{s.product}</p>

                <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-lg bg-navy-900/75 p-2">
                    <div className="text-[10px] text-slate-500">Listed Price</div>
                    <div className="font-semibold text-emerald-300">{s.listed_price}</div>
                  </div>
                  <div className="rounded-lg bg-navy-900/75 p-2">
                    <div className="text-[10px] text-slate-500">MOQ</div>
                    <div className="flex items-center gap-1 font-semibold text-slate-200">
                      <Package className="h-3 w-3 text-blue-400" />
                      <span className="truncate">{s.moq}</span>
                    </div>
                  </div>
                </div>

                <div className="mt-2.5 space-y-1 text-[11px] text-slate-400">
                  <div className="flex items-start gap-1.5">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-400" />
                    <span>{s.location}</span>
                  </div>
                  {s.shipping_info && (
                    <div className="flex items-start gap-1.5">
                      <Truck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-violet-400" />
                      <span>{s.shipping_info}</span>
                    </div>
                  )}
                  {s.contact_info && (
                    <div className="flex items-start gap-1.5">
                      <Phone className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span>{s.contact_info}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-800/70 pt-2.5">
                {(() => {
                  const extSite = normalizeWebsiteUrl(s.website);
                  if (!extSite) return null;
                  return (
                    <a
                      href={extSite}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-navy-900 px-2 py-1 text-[11px] font-medium text-blue-300 hover:border-blue-500/50"
                    >
                      <Globe className="h-3 w-3" />
                      Website
                    </a>
                  );
                })()}
                {s.source_url && s.source_url.startsWith("http") && (
                  <a
                    href={s.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-navy-900 px-2 py-1 text-[11px] font-medium text-slate-200 hover:border-emerald-500/50"
                  >
                    Source
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
                {s.source_url && s.source_url.startsWith("/") && (
                  <button
                    type="button"
                    onClick={() => {
                      if (onNavigatePath) {
                        onNavigatePath(s.source_url!);
                      } else {
                        window.location.href = s.source_url!;
                      }
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-violet-500/40 bg-violet-500/15 px-2 py-1 text-[11px] font-medium text-violet-200 hover:border-violet-400 hover:text-white"
                  >
                    Open Page
                    <ArrowUpRight className="h-3 w-3" />
                  </button>
                )}
                {onSaveSupplier && (
                  <button
                    type="button"
                    onClick={() => onSaveSupplier(s)}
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
