import React, { useEffect, useState } from "react";
import { apiClient } from "../services/api";
import type { SaleRecord } from "../types/business";

export const SalesPage: React.FC = () => {
  const [sales, setSales] = useState<SaleRecord[]>([]);
  const [days, setDays] = useState<number>(30);

  useEffect(() => {
    apiClient.get<SaleRecord[]>("/sales", { params: { days } }).then((r) => setSales(r.data));
  }, [days]);

  const totalRev = sales.reduce((acc, s) => acc + s.total_amount, 0);
  const totalProfit = sales.reduce((acc, s) => acc + s.gross_profit, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-white">Wholesale Sales Ledger</h2>
          <p className="text-xs text-slate-400">
            Showing {sales.length} invoices • Revenue ₹{totalRev.toLocaleString(undefined, { maximumFractionDigits: 2 })} • Profit ₹
            {totalProfit.toLocaleString(undefined, { maximumFractionDigits: 2 })}
          </p>
        </div>

        <div className="flex rounded-xl border border-slate-800 bg-navy-900 p-1">
          {[7, 30, 90].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`rounded-lg px-3 py-1 text-xs font-medium ${
                days === d ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Last {d}d
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-slate-800 bg-navy-900/80">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm">
            <thead>
              <tr className="border-b border-slate-800 bg-navy-950/60 text-slate-400">
                <th className="px-4 py-3">Invoice</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Segment</th>
                <th className="px-4 py-3">Revenue</th>
                <th className="px-4 py-3">Profit</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {sales.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-xs text-slate-400">
                    No sales recorded yet. Add products and record sales in Products &amp; Tracking to build your ledger.
                  </td>
                </tr>
              ) : (
                sales.map((s) => (
                <tr key={s.id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3 font-mono text-xs text-blue-300">{s.invoice_number}</td>
                  <td className="px-4 py-3 text-slate-300">{s.sale_date}</td>
                  <td className="px-4 py-3 font-medium text-white">{s.customer_name}</td>
                  <td className="px-4 py-3 text-slate-400">{s.customer_segment}</td>
                  <td className="px-4 py-3 text-slate-100">₹{s.total_amount.toLocaleString()}</td>
                  <td className="px-4 py-3 text-emerald-300">₹{s.gross_profit.toLocaleString()}</td>
                  <td className="px-4 py-3 capitalize text-xs">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-medium ${
                        s.payment_status === "paid"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {s.payment_status}
                    </span>
                  </td>
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
