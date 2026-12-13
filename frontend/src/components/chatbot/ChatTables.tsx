import React, { useMemo, useState } from "react";
import { ArrowUpDown, Download, Search } from "lucide-react";
import type { TablePayload } from "../../types/assistant";

interface ChatTablesProps {
  tables: TablePayload[];
}

function renderCellBadge(cell: string | number): React.ReactNode {
  const val = String(cell);
  const lower = val.toLowerCase();

  if (lower === "critical" || lower === "out of stock") {
    return (
      <span className="inline-flex items-center rounded-full border border-rose-500/30 bg-rose-500/15 px-2.5 py-0.5 text-xs font-semibold text-rose-300">
        {val}
      </span>
    );
  }
  if (lower === "high" || lower === "low stock") {
    return (
      <span className="inline-flex items-center rounded-full border border-amber-500/30 bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-300">
        {val}
      </span>
    );
  }
  if (lower === "medium" || lower === "overstocked") {
    return (
      <span className="inline-flex items-center rounded-full border border-violet-500/30 bg-violet-500/15 px-2.5 py-0.5 text-xs font-semibold text-violet-300">
        {val}
      </span>
    );
  }
  if (lower === "healthy" || lower === "low") {
    return (
      <span className="inline-flex items-center rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
        {val}
      </span>
    );
  }
  return val;
}

function parseSortableValue(v: string | number): number | string {
  if (typeof v === "number") return v;
  const cleaned = v.replace(/[$,%\s,]/g, "").replace(/days?/i, "");
  const num = Number(cleaned);
  if (!Number.isNaN(num) && cleaned !== "") return num;
  return v.toLowerCase();
}

function exportTableCsv(table: TablePayload): void {
  const escape = (cell: string | number) => {
    const s = String(cell).replace(/"/g, '""');
    return `"${s}"`;
  };
  const lines = [
    table.columns.map(escape).join(","),
    ...table.rows.map((row) => row.map(escape).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${table.title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

const InteractiveTableCard: React.FC<{ table: TablePayload }> = ({ table }) => {
  const [filterText, setFilterText] = useState("");
  const [sortCol, setSortCol] = useState<number | null>(null);
  const [sortAsc, setSortAsc] = useState(true);

  const displayedRows = useMemo(() => {
    let rows = table.rows;
    if (filterText.trim()) {
      const q = filterText.trim().toLowerCase();
      rows = rows.filter((r) => r.some((cell) => String(cell).toLowerCase().includes(q)));
    }
    if (sortCol !== null) {
      rows = [...rows].sort((a, b) => {
        const av = parseSortableValue(a[sortCol] ?? "");
        const bv = parseSortableValue(b[sortCol] ?? "");
        if (typeof av === "number" && typeof bv === "number") {
          return sortAsc ? av - bv : bv - av;
        }
        return sortAsc
          ? String(av).localeCompare(String(bv))
          : String(bv).localeCompare(String(av));
      });
    }
    return rows;
  }, [table.rows, filterText, sortCol, sortAsc]);

  const handleSort = (colIdx: number) => {
    if (sortCol === colIdx) {
      setSortAsc((prev) => !prev);
    } else {
      setSortCol(colIdx);
      setSortAsc(true);
    }
  };

  return (
    <div className="overflow-hidden rounded-xl border border-slate-800/90 bg-navy-950/80 shadow-md">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 bg-navy-900/80 px-4 py-2.5">
        <h4 className="text-xs font-semibold uppercase tracking-wider text-blue-300">
          {table.title}
        </h4>
        <div className="flex items-center gap-2">
          {table.rows.length > 4 && (
            <div className="relative">
              <Search className="pointer-events-none absolute left-2 top-1.5 h-3 w-3 text-slate-500" />
              <input
                type="text"
                value={filterText}
                onChange={(e) => setFilterText(e.target.value)}
                placeholder="Filter rows..."
                className="w-32 rounded-lg border border-slate-800 bg-navy-950 py-1 pl-6 pr-2 text-[11px] text-slate-200 placeholder-slate-500 focus:border-blue-500/50 focus:outline-none"
              />
            </div>
          )}
          <button
            type="button"
            onClick={() => exportTableCsv(table)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700/80 bg-navy-950/80 px-2 py-1 text-[11px] font-medium text-slate-300 transition hover:border-blue-500/50 hover:text-white"
            title="Download CSV"
          >
            <Download className="h-3 w-3" />
            CSV
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs sm:text-sm">
          <thead>
            <tr className="border-b border-slate-800/80 bg-navy-900/40 text-slate-400">
              {table.columns.map((col, cIdx) => (
                <th key={cIdx} className="whitespace-nowrap px-4 py-2.5 font-medium">
                  <button
                    type="button"
                    onClick={() => handleSort(cIdx)}
                    className="inline-flex items-center gap-1 hover:text-slate-200"
                  >
                    {col}
                    <ArrowUpDown className="h-3 w-3 opacity-50" />
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {displayedRows.map((row, rIdx) => (
              <tr key={rIdx} className="transition-colors hover:bg-slate-800/30">
                {row.map((cell, cellIdx) => (
                  <td
                    key={cellIdx}
                    className={`whitespace-nowrap px-4 py-2.5 ${
                      cellIdx === 0 ? "font-medium text-slate-100" : "text-slate-300"
                    }`}
                  >
                    {renderCellBadge(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const ChatTables: React.FC<ChatTablesProps> = ({ tables }) => {
  if (!tables || tables.length === 0) return null;

  return (
    <div className="mt-4 space-y-4">
      {tables.map((table, idx) => (
        <InteractiveTableCard key={`${table.title}-${idx}`} table={table} />
      ))}
    </div>
  );
};
