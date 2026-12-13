import React from "react";
import { Download, FileText, X } from "lucide-react";
import type { ResearchReportItem } from "../../types/assistant";
import { parseUtcDate } from "../../utils/date";
import { CitationList } from "./CitationList";

interface ReportViewerModalProps {
  report: ResearchReportItem | null;
  onClose: () => void;
}

export const ReportViewerModal: React.FC<ReportViewerModalProps> = ({ report, onClose }) => {
  if (!report) return null;

  const handleDownload = () => {
    const blob = new Blob([`# ${report.title}\n\n${report.report_markdown}`], {
      type: "text/markdown;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${report.title.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="flex max-h-[85vh] w-full max-w-3xl flex-col rounded-2xl border border-slate-800 bg-navy-900 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileText className="h-5 w-5 shrink-0 text-blue-400" />
            <div className="min-w-0">
              <h3 className="truncate text-base font-bold text-white">{report.title}</h3>
              <p className="text-xs text-slate-400">
                Saved {parseUtcDate(report.created_at).toLocaleString()}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleDownload}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-500"
            >
              <Download className="h-3.5 w-3.5" />
              Export .md
            </button>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">
            {report.report_markdown}
          </div>
          {report.sources && report.sources.length > 0 && (
            <CitationList
              citations={report.sources.map((s) => ({
                title: s.title,
                source_name: s.source_name,
                url: s.url,
                findings: s.findings || "",
                published_at: s.published_at,
                retrieved_at: s.retrieved_at,
              }))}
            />
          )}
        </div>
      </div>
    </div>
  );
};
