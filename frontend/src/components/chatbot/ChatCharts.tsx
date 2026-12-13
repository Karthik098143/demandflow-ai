import React, { useRef, useState } from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { Bar, Doughnut, Line } from "react-chartjs-2";
import { BarChart2, Download, LineChart } from "lucide-react";
import type { ChartPayload } from "../../types/assistant";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
  Filler
);

interface ChatChartsProps {
  charts: ChartPayload[];
}

const InteractiveChartCard: React.FC<{ chart: ChartPayload }> = ({ chart }) => {
  const [viewType, setViewType] = useState<"line" | "bar" | "doughnut">(chart.chart_type);
  const chartRef = useRef<any>(null);

  const data = {
    labels: chart.labels,
    datasets: chart.datasets.map((ds) => ({
      ...ds,
      borderColor: ds.borderColor || (viewType === "line" ? "#3b82f6" : undefined),
      borderWidth: 2,
      borderRadius: viewType === "bar" ? 6 : undefined,
      pointRadius: viewType === "line" ? 2.5 : undefined,
    })),
  };

  const commonOptions = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: { color: "#cbd5e1", font: { size: 11 } },
      },
      tooltip: {
        backgroundColor: "#0f172a",
        titleColor: "#f8fafc",
        bodyColor: "#cbd5e1",
        borderColor: "#334155",
        borderWidth: 1,
      },
    },
    scales:
      viewType === "doughnut"
        ? undefined
        : {
            x: {
              ticks: { color: "#94a3b8", maxRotation: 35, font: { size: 10 } },
              grid: { color: "rgba(51, 65, 85, 0.35)" },
            },
            y: {
              ticks: { color: "#94a3b8", font: { size: 10 } },
              grid: { color: "rgba(51, 65, 85, 0.35)" },
            },
          },
  };

  const handleDownloadPng = () => {
    const instance = chartRef.current;
    if (!instance || typeof instance.toBase64Image !== "function") return;
    const url = instance.toBase64Image();
    const a = document.createElement("a");
    a.href = url;
    a.download = `${chart.title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.png`;
    a.click();
  };

  return (
    <div className="rounded-xl border border-slate-800/90 bg-navy-950/80 p-4 shadow-md">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-violet-300">
          {chart.title}
        </h4>
        <div className="flex items-center gap-1.5">
          {chart.chart_type !== "doughnut" && (
            <div className="flex rounded-lg border border-slate-800 bg-navy-900 p-0.5">
              <button
                type="button"
                onClick={() => setViewType("bar")}
                className={`rounded p-1 transition ${
                  viewType === "bar" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
                }`}
                title="Bar chart"
              >
                <BarChart2 className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setViewType("line")}
                className={`rounded p-1 transition ${
                  viewType === "line" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
                }`}
                title="Line chart"
              >
                <LineChart className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
          <button
            type="button"
            onClick={handleDownloadPng}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-800 bg-navy-900 px-2 py-1 text-[11px] text-slate-300 hover:border-violet-500/50 hover:text-white"
            title="Download chart image"
          >
            <Download className="h-3 w-3" />
            PNG
          </button>
        </div>
      </div>

      <div className="h-64 w-full">
        {viewType === "line" && <Line ref={chartRef} data={data} options={commonOptions} />}
        {viewType === "bar" && <Bar ref={chartRef} data={data} options={commonOptions} />}
        {viewType === "doughnut" && (
          <Doughnut
            ref={chartRef}
            data={data}
            options={{
              ...commonOptions,
              cutout: "62%",
            }}
          />
        )}
      </div>
    </div>
  );
};

export const ChatCharts: React.FC<ChatChartsProps> = ({ charts }) => {
  if (!charts || charts.length === 0) return null;

  return (
    <div className="mt-4 grid grid-cols-1 gap-4">
      {charts.map((chart, idx) => (
        <InteractiveChartCard key={`${chart.title}-${idx}`} chart={chart} />
      ))}
    </div>
  );
};
