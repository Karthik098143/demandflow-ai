import React, { useEffect, useState } from "react";
import { PackagePlus, X } from "lucide-react";
import { productService } from "../services/productService";
import type { ProductTrackingSummary } from "../types/business";

export interface RestockTarget {
  productId: number;
  productName: string;
  unit: string;
  currentStock?: number;
  unitCost?: number;
  recommendedQty?: number;
}

interface RestockModalProps {
  target: RestockTarget | null;
  onClose: () => void;
  onSuccess: (updated: ProductTrackingSummary, addedQty: number) => void;
}

export const RestockModal: React.FC<RestockModalProps> = ({ target, onClose, onSuccess }) => {
  const [quantity, setQuantity] = useState<number>(50);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (target) {
      setQuantity(target.recommendedQty && target.recommendedQty > 0 ? target.recommendedQty : 50);
      setError(null);
    }
  }, [target]);

  if (!target) return null;

  const estCost = target.unitCost ? Math.round(quantity * target.unitCost * 100) / 100 : null;
  const presets = [25, 50, 100];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const qty = Number(quantity);
    if (!Number.isFinite(qty) || qty <= 0) {
      setError("Please enter a positive restock quantity.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const updated = await productService.adjustStock(target.productId, {
        adjustment_type: "restock",
        quantity: qty,
      });
      onSuccess(updated, qty);
      onClose();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        "Could not restock product.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-navy-900 p-6 shadow-2xl">
        <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <PackagePlus className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-bold text-white">Restock — {target.productName}</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            aria-label="Close restock dialog"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error && (
          <div className="mb-3 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          {target.currentStock !== undefined && (
            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-navy-950/70 px-3 py-2.5 text-slate-300">
              <span>Current Stock</span>
              <strong className="text-white">
                {target.currentStock} {target.unit}s
              </strong>
            </div>
          )}

          <div>
            <label className="mb-1.5 block font-medium text-slate-300">
              Add Quantity ({target.unit}s) *
            </label>
            <input
              type="number"
              min={1}
              required
              value={quantity}
              onChange={(e) => setQuantity(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-800 bg-navy-950 px-3 py-2 text-sm text-white focus:border-emerald-500 focus:outline-none"
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {target.recommendedQty && target.recommendedQty > 0 && (
                <button
                  type="button"
                  onClick={() => setQuantity(target.recommendedQty!)}
                  className="rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-[11px] font-medium text-emerald-200 hover:bg-emerald-500/25"
                >
                  Recommended (+{target.recommendedQty})
                </button>
              )}
              {presets.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setQuantity(p)}
                  className="rounded-lg border border-slate-700 bg-navy-950 px-2.5 py-1 text-[11px] text-slate-300 hover:border-blue-500/50 hover:text-white"
                >
                  +{p}
                </button>
              ))}
            </div>
          </div>

          {estCost !== null && (
            <div className="flex items-center justify-between rounded-xl border border-slate-800 bg-navy-950/50 px-3 py-2 text-slate-300">
              <span>Estimated Restock Cost</span>
              <strong className="text-emerald-300">₹{estCost.toLocaleString()}</strong>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-700 px-4 py-2 text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <PackagePlus className="h-3.5 w-3.5" />
              {submitting ? "Restocking..." : "Confirm Restock"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
