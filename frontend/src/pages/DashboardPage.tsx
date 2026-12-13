import React, { useEffect, useState } from "react";
import { Line, Bar } from "react-chartjs-2";
import {
  AlertTriangle,
  DollarSign,
  Package,
  ShoppingCart,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { apiClient } from "../services/api";
import type { DashboardOverview } from "../types/business";

interface DashboardPageProps {
  onOpenCopilot: () => void;
}

export const DashboardPage: React.FC<DashboardPageProps> = ({ onOpenCopilot }) => {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient
      .get<DashboardOverview>("/dashboard/overview")
      .then((res) => setData(res.data))
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-400">
        Loading DemandFlow analytics...
      </div>
    );
  }

  const { kpis, revenue_trend, top_products } = data;

  const cards = [
    {
      label: "Total Historical Revenue",
      value: `₹${kpis.total_revenue.toLocaleString()}`,
      sub: `Gross Profit: ₹${kpis.gross_profit.toLocaleString()}`,
      icon: DollarSign,
      color: "text-blue-400 bg-blue-500/15 border-blue-500/25",
    },
    {
      label: "This Month Revenue",
      value: `₹${kpis.this_month_revenue.toLocaleString()}`,
      sub: `${kpis.month_growth_pct >= 0 ? "+" : ""}${kpis.month_growth_pct}% vs last month`,
      icon: TrendingUp,
      color: "text-emerald-400 bg-emerald-500/15 border-emerald-500/25",
    },
    {
      label: "Inventory Valuation",
      value: `₹${kpis.inventory_value.toLocaleString()}`,
      sub: `${kpis.total_products} Active SKUs`,
      icon: Package,
      color: "text-violet-400 bg-violet-500/15 border-violet-500/25",
    },
    {
      label: "Stock Risk Alerts",
      value: `${kpis.out_of_stock_count + kpis.low_stock_count} SKUs`,
      sub: `${kpis.out_of_stock_count} Out of Stock • ${kpis.low_stock_count} Low`,
      icon: AlertTriangle,
      color: "text-amber-400 bg-amber-500/15 border-amber-500/25",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Copilot Banner */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-blue-500/30 bg-gradient-to-r from-blue-950/70 via-navy-900 to-violet-950/70 p-5 sm:flex-row sm:items-center">
        <div className="flex items-start gap-3.5">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-lg shadow-blue-500/25">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white">DemandFlow Copilot is Ready</h2>
            <p className="mt-0.5 text-xs text-slate-300">
              Ask natural-language questions about sales performance, low-stock risks, ML demand
              forecasts, and smart restocking priorities.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onOpenCopilot}
          className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-blue-600/20 transition hover:brightness-110"
        >
          <Sparkles className="h-4 w-4" />
          Open DemandFlow Copilot
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="rounded-2xl border border-slate-800/90 bg-navy-900/80 p-5 shadow-md"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{c.label}</span>
                <div className={`flex h-9 w-9 items-center justify-center rounded-xl border ${c.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-white">{c.value}</div>
              <div className="mt-1 text-xs text-slate-400">{c.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="min-w-0 rounded-2xl border border-slate-800/90 bg-navy-900/80 p-5">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">30-Day Wholesale Revenue Trend</h3>
            <span className="inline-flex items-center gap-1 text-xs text-slate-400">
              <ShoppingCart className="h-3.5 w-3.5" /> {kpis.total_orders} orders total
            </span>
          </div>
          <div className="h-64">
            <Line
              data={{
                labels: revenue_trend.map((r) => r.date),
                datasets: [
                  {
                    label: "Daily Revenue (₹)",
                    data: revenue_trend.map((r) => r.revenue),
                    borderColor: "#3b82f6",
                    backgroundColor: "rgba(59, 130, 246, 0.16)",
                    tension: 0.35,
                    fill: true,
                  },
                ],
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#cbd5e1" } } },
                scales: {
                  x: { ticks: { color: "#94a3b8", maxTicksLimit: 8 }, grid: { color: "rgba(51,65,85,0.3)" } },
                  y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(51,65,85,0.3)" } },
                },
              }}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/90 bg-navy-900/80 p-5">
          <h3 className="mb-4 text-sm font-semibold text-white">Top Revenue Products</h3>
          <div className="h-64">
            <Bar
              data={{
                labels: top_products.map((p) => p.name),
                datasets: [
                  {
                    label: "Revenue (₹)",
                    data: top_products.map((p) => p.revenue),
                    backgroundColor: "#8b5cf6",
                    borderRadius: 6,
                  },
                ],
              }}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { labels: { color: "#cbd5e1" } } },
                scales: {
                  x: { ticks: { color: "#94a3b8", font: { size: 10 } }, grid: { color: "rgba(51,65,85,0.3)" } },
                  y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(51,65,85,0.3)" } },
                },
              }}
            />
          </div>
        </div>
      </div>
    </div>
  );
};
