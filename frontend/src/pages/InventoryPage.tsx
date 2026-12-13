import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, PackagePlus } from "lucide-react";
import { RestockModal, type RestockTarget } from "../components/RestockModal";
import { apiClient } from "../services/api";
import type { ProductInventoryItem, RestockRecommendation } from "../types/business";

export const InventoryPage: React.FC = () => {
  const [items, setItems] = useState<ProductInventoryItem[]>([]);
  const [restock, setRestock] = useState<RestockRecommendation[]>([]);
  const [filter, setFilter] = useState<string>("all");
  const [restockTarget, setRestockTarget] = useState<RestockTarget | null>(null);
  const [flashMessage, setFlashMessage] = useState<string | null>(null);

  const loadInventory = useCallback(async () => {
    const [invRes, recRes] = await Promise.all([
      apiClient.get<ProductInventoryItem[]>("/inventory"),
      apiClient.get<RestockRecommendation[]>("/restocking"),
    ]);
    setItems(invRes.data);
    setRestock(recRes.data);
  }, []);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  const filtered = filter === "all" ? items : items.filter((i) => i.stock_status === filter);
  const recQtyByProductId = new Map(restock.map((r) => [r.product_id, r.recommended_qty]));

  const badge = (status: string) => {
    const styles: Record<string, string> = {
      out_of_stock: "border-rose-500/30 bg-rose-500/15 text-rose-300",
      low_stock: "border-amber-500/30 bg-amber-500/15 text-amber-300",
      overstocked: "border-violet-500/30 bg-violet-500/15 text-violet-300",
      healthy: "border-emerald-500/30 bg-emerald-500/15 text-emerald-300",
    };
    return (
      <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles[status] || ""}`}>
        {status.replace("_", " ")}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold text-white">Inventory &amp; Smart Restocking</h2>
        <div className="flex flex-wrap gap-2">
          {["all", "out_of_stock", "low_stock", "overstocked", "healthy"].map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => setFilter(f)}
              className={`rounded-xl border px-3 py-1.5 text-xs font-medium capitalize transition ${
                filter === f
                  ? "border-blue-500 bg-blue-500/20 text-white"
                  : "border-slate-800 bg-navy-900 text-slate-400 hover:text-white"
              }`}
            >
              {f.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      {flashMessage && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-2.5 text-xs font-medium text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{flashMessage}</span>
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-navy-900/80">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm">
            <thead>
              <tr className="border-b border-slate-800 bg-navy-950/60 text-slate-400">
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Stock</th>
                <th className="px-4 py-3">Threshold</th>
                <th className="px-4 py-3">Value (Cost)</th>
                <th className="px-4 py-3">Supplier</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-xs text-slate-400">
                    No inventory items yet. Add products in Products &amp; Tracking to start monitoring warehouse stock.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                <tr key={item.id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3 font-medium text-white">{item.name}</td>
                  <td className="px-4 py-3 text-slate-400">{item.category}</td>
                  <td className="px-4 py-3 text-slate-200">
                    {item.current_stock} {item.unit}s
                  </td>
                  <td className="px-4 py-3 text-slate-400">{item.reorder_threshold}</td>
                  <td className="px-4 py-3 text-slate-200">₹{item.inventory_value.toLocaleString()}</td>
                  <td className="px-4 py-3 text-slate-400">{item.supplier_name}</td>
                  <td className="px-4 py-3 capitalize">{badge(item.stock_status)}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() =>
                        setRestockTarget({
                          productId: item.id,
                          productName: item.name,
                          unit: item.unit,
                          currentStock: item.current_stock,
                          unitCost: item.unit_cost,
                          recommendedQty: recQtyByProductId.get(item.id),
                        })
                      }
                      className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-xs font-medium text-emerald-200 transition hover:bg-emerald-500/25"
                    >
                      <PackagePlus className="h-3.5 w-3.5" />
                      Restock
                    </button>
                  </td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-navy-900/80">
        <div className="border-b border-slate-800 bg-navy-950/60 px-4 py-3">
          <h3 className="text-sm font-semibold text-amber-300">ML-Driven Restock Priorities</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">30d Demand</th>
                <th className="px-4 py-3">Recommended Qty</th>
                <th className="px-4 py-3">Est. Cost</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Lead Time</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {restock.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-xs text-slate-400">
                    No restock alerts right now.
                  </td>
                </tr>
              ) : (
                restock.map((r) => (
                <tr key={r.product_id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3 font-medium text-white">{r.product_name}</td>
                  <td className="px-4 py-3 text-slate-300">{r.predicted_demand_30d}</td>
                  <td className="px-4 py-3 font-semibold text-blue-300">
                    {r.recommended_qty} {r.unit}s
                  </td>
                  <td className="px-4 py-3 text-slate-200">₹{r.estimated_cost.toLocaleString()}</td>
                  <td className="px-4 py-3 uppercase text-xs font-semibold text-amber-300">{r.priority}</td>
                  <td className="px-4 py-3 text-slate-400">{r.supplier_lead_time_days} days</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => {
                        const invItem = items.find((i) => i.id === r.product_id);
                        setRestockTarget({
                          productId: r.product_id,
                          productName: r.product_name,
                          unit: r.unit,
                          currentStock: r.current_stock,
                          unitCost: invItem?.unit_cost,
                          recommendedQty: r.recommended_qty,
                        });
                      }}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-emerald-500"
                    >
                      <PackagePlus className="h-3.5 w-3.5" />
                      Restock
                    </button>
                  </td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <RestockModal
        target={restockTarget}
        onClose={() => setRestockTarget(null)}
        onSuccess={async (updated, addedQty) => {
          await loadInventory();
          setFlashMessage(
            `Restocked +${addedQty} ${updated.unit}s for ${updated.name} (Current stock: ${updated.current_stock} ${updated.unit}s).`
          );
          setTimeout(() => setFlashMessage(null), 4500);
        }}
      />
    </div>
  );
};
