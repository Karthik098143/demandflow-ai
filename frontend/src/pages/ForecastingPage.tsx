import React, { useCallback, useEffect, useState } from "react";
import { Line } from "react-chartjs-2";
import { CheckCircle2, PackagePlus } from "lucide-react";
import { RestockModal, type RestockTarget } from "../components/RestockModal";
import { apiClient } from "../services/api";
import type { ProductForecastResponse, ProductInventoryItem, ProductOption } from "../types/business";

export const ForecastingPage: React.FC = () => {
  const [products, setProducts] = useState<ProductOption[]>([]);
  const [inventoryMap, setInventoryMap] = useState<Record<number, ProductInventoryItem>>({});
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [horizon, setHorizon] = useState<number>(30);
  const [forecast, setForecast] = useState<ProductForecastResponse | null>(null);
  const [restockTarget, setRestockTarget] = useState<RestockTarget | null>(null);
  const [flashMessage, setFlashMessage] = useState<string | null>(null);

  const loadInventoryMap = useCallback(async () => {
    try {
      const res = await apiClient.get<ProductInventoryItem[]>("/inventory");
      const next: Record<number, ProductInventoryItem> = {};
      res.data.forEach((item) => {
        next[item.id] = item;
      });
      setInventoryMap(next);
    } catch {
      // Keep UI functional
    }
  }, []);

  useEffect(() => {
    apiClient.get<ProductOption[]>("/products").then((r) => {
      setProducts(r.data);
      if (r.data.length > 0) setSelectedId(r.data[0].id);
    });
    loadInventoryMap();
  }, [loadInventoryMap]);

  useEffect(() => {
    if (!selectedId) {
      setForecast(null);
      return;
    }
    apiClient
      .get<ProductForecastResponse>(`/forecasts/${selectedId}`, { params: { horizon_days: horizon } })
      .then((r) => setForecast(r.data))
      .catch(() => setForecast(null));
  }, [selectedId, horizon]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-lg font-bold text-white">ML Demand Forecasting Engine</h2>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={selectedId ?? ""}
            onChange={(e) => setSelectedId(e.target.value ? Number(e.target.value) : null)}
            disabled={products.length === 0}
            className="rounded-xl border border-slate-800 bg-navy-900 px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none disabled:opacity-50"
          >
            {products.length === 0 ? (
              <option value="">No products available yet</option>
            ) : (
              products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.sku})
                </option>
              ))
            )}
          </select>

          <div className="flex rounded-xl border border-slate-800 bg-navy-900 p-1">
            {[7, 15, 30].map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setHorizon(d)}
                className={`rounded-lg px-3 py-1 text-xs font-medium ${
                  horizon === d ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                {d} Days
              </button>
            ))}
          </div>

          {selectedId && (
            <button
              type="button"
              onClick={() => {
                const selectedProd = products.find((p) => p.id === selectedId);
                const invItem = inventoryMap[selectedId];
                const suggestedQty =
                  forecast && forecast.total_predicted_demand > 0
                    ? Math.max(10, Math.ceil(forecast.total_predicted_demand / 5) * 5)
                    : 50;
                setRestockTarget({
                  productId: selectedId,
                  productName: selectedProd?.name || forecast?.product_name || "Product",
                  unit: selectedProd?.unit || forecast?.unit || "unit",
                  currentStock: invItem?.current_stock,
                  unitCost: invItem?.unit_cost,
                  recommendedQty: suggestedQty,
                });
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white shadow-md shadow-emerald-600/20 transition hover:bg-emerald-500"
            >
              <PackagePlus className="h-3.5 w-3.5" />
              Restock Product
            </button>
          )}
        </div>
      </div>

      {flashMessage && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/35 bg-emerald-500/10 px-4 py-2.5 text-xs font-medium text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{flashMessage}</span>
        </div>
      )}

      {products.length === 0 && (
        <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-8 text-center text-sm text-slate-400">
          No products in your workspace yet. Add products and record sales in <strong className="text-slate-200">Products &amp; Tracking</strong> to run ML demand forecasts.
        </div>
      )}

      {forecast && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-4">
              <div className="text-xs text-slate-400">ML Model</div>
              <div className="mt-1 text-base font-bold text-blue-300">{forecast.model_name}</div>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-4">
              <div className="text-xs text-slate-400">Predicted {horizon}d Demand</div>
              <div className="mt-1 text-xl font-bold text-white">
                {forecast.total_predicted_demand.toLocaleString()} {forecast.unit}s
              </div>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-4">
              <div className="text-xs text-slate-400">Trend Signal</div>
              <div className="mt-1 text-xl font-bold capitalize text-emerald-300">
                {forecast.trend_direction} ({forecast.trend_change_pct >= 0 ? "+" : ""}
                {forecast.trend_change_pct}%)
              </div>
            </div>
            <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-4">
              <div className="text-xs text-slate-400">Backtest MAE</div>
              <div className="mt-1 text-xl font-bold text-violet-300">
                {forecast.mae ?? "N/A"} units/day
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-5">
            <h3 className="mb-4 text-sm font-semibold text-white">
              {forecast.product_name} — {horizon}-Day Forecast with 90% Confidence Band
            </h3>
            <div className="h-72">
              <Line
                data={{
                  labels: forecast.forecast_series.map((p) => p.date),
                  datasets: [
                    {
                      label: "Predicted Demand",
                      data: forecast.forecast_series.map((p) => p.predicted_quantity),
                      borderColor: "#3b82f6",
                      backgroundColor: "rgba(59, 130, 246, 0.16)",
                      tension: 0.35,
                      fill: true,
                    },
                    {
                      label: "Upper Bound",
                      data: forecast.forecast_series.map((p) => p.confidence_upper),
                      borderColor: "#8b5cf6",
                      tension: 0.35,
                    },
                  ],
                }}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: { legend: { labels: { color: "#cbd5e1" } } },
                  scales: {
                    x: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(51,65,85,0.3)" } },
                    y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(51,65,85,0.3)" } },
                  },
                }}
              />
            </div>
          </div>
        </>
      )}

      <RestockModal
        target={restockTarget}
        onClose={() => setRestockTarget(null)}
        onSuccess={async (updated, addedQty) => {
          await loadInventoryMap();
          setFlashMessage(
            `Restocked +${addedQty} ${updated.unit}s for ${updated.name} (Current stock: ${updated.current_stock} ${updated.unit}s).`
          );
          setTimeout(() => setFlashMessage(null), 4500);
        }}
      />
    </div>
  );
};
