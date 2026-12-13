import React, { useState } from "react";
import { ArrowUpRight, Check, Copy, ExternalLink } from "lucide-react";

/** Render inline Markdown (**bold**, *italic*, `code`, [label](/route), [label](https://...), bare URLs). */
export function formatInline(
  text: string,
  onNavigatePath?: (path: string) => void
): React.ReactNode[] {
  const tokenRegex =
    /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\((?:https?:\/\/|\/|www\.)[^)\s]+\)|https?:\/\/[^\s<>()]+)/g;
  const parts = text.split(tokenRegex);
  return parts.map((part, idx) => {
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-white">
          {formatInline(part.slice(2, -2), onNavigatePath)}
        </strong>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={idx} className="italic text-slate-300">
          {formatInline(part.slice(1, -1), onNavigatePath)}
        </em>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-800/90 px-1.5 py-0.5 text-xs font-mono text-blue-300"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    const mdInternal = part.match(/^\[([^\]]+)\]\((\/[^)\s]*)\)$/);
    if (mdInternal) {
      const routePath = mdInternal[2];
      return (
        <button
          key={idx}
          type="button"
          onClick={() => {
            if (onNavigatePath) {
              onNavigatePath(routePath);
            } else {
              window.location.href = routePath;
            }
          }}
          className="inline-flex items-center gap-0.5 font-medium text-blue-300 underline decoration-blue-500/50 underline-offset-2 hover:text-blue-200"
        >
          {mdInternal[1]}
          <ArrowUpRight className="inline h-3 w-3" />
        </button>
      );
    }
    const mdExternal = part.match(/^\[([^\]]+)\]\(((?:https?:\/\/|www\.)[^)\s]+)\)$/);
    if (mdExternal) {
      const href = mdExternal[2].startsWith("www.") ? `https://${mdExternal[2]}` : mdExternal[2];
      return (
        <a
          key={idx}
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-0.5 font-medium text-blue-400 underline decoration-blue-500/40 underline-offset-2 hover:text-blue-300"
        >
          {mdExternal[1]}
          <ExternalLink className="inline h-3 w-3" />
        </a>
      );
    }
    if (/^https?:\/\/[^\s<>()]+$/.test(part)) {
      const cleanUrl = part.replace(/[.,;!?]+$/, "");
      const trailing = part.slice(cleanUrl.length);
      return (
        <React.Fragment key={idx}>
          <a
            href={cleanUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-blue-400 underline decoration-blue-500/40 underline-offset-2 hover:text-blue-300"
          >
            {cleanUrl}
          </a>
          {trailing}
        </React.Fragment>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

const CodeBlock: React.FC<{ code: string; language: string }> = ({ code, language }) => {
  const [copied, setCopied] = useState(false);

  const handleCopyCode = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore
    }
  };

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-slate-800 bg-navy-950">
      <div className="flex items-center justify-between border-b border-slate-800 bg-navy-900/90 px-3 py-1.5 text-[11px] text-slate-400">
        <span className="font-mono">{language || "code"}</span>
        <button
          type="button"
          onClick={handleCopyCode}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-slate-800 hover:text-white"
        >
          {copied ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 text-xs font-mono leading-relaxed text-blue-200">
        <code>{code}</code>
      </pre>
    </div>
  );
};

/** Render block-level Markdown (headings, lists, tables, code fences) with clickable links. */
export function renderFormattedMarkdown(
  text: string,
  onNavigatePath?: (path: string) => void
): React.ReactNode {
  const lines = text.split("\n");
  const elements: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];
  let tableBuffer: string[] = [];
  let inCodeBlock = false;
  let codeLang = "";
  let codeLines: string[] = [];

  const flushBullets = (keyPrefix: string) => {
    if (bulletBuffer.length === 0) return;
    elements.push(
      <ul key={keyPrefix} className="my-2 space-y-1.5 pl-4">
        {bulletBuffer.map((item, i) => (
          <li key={i} className="flex items-start gap-2 text-sm leading-relaxed text-slate-200">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-400" />
            <span>{formatInline(item, onNavigatePath)}</span>
          </li>
        ))}
      </ul>
    );
    bulletBuffer = [];
  };

  const flushTable = (keyPrefix: string) => {
    if (tableBuffer.length === 0) return;
    const parseRow = (row: string) =>
      row
        .trim()
        .replace(/^\|/, "")
        .replace(/\|$/, "")
        .split("|")
        .map((c) => c.trim());

    const parsedRows = tableBuffer.map(parseRow).filter((r) => r.some((cell) => cell.length > 0));
    if (parsedRows.length >= 2 && parsedRows[1].every((c) => /^:?-{2,}:?$/.test(c))) {
      const headers = parsedRows[0];
      const bodyRows = parsedRows.slice(2);
      elements.push(
        <div key={keyPrefix} className="my-3 overflow-x-auto rounded-xl border border-slate-800 bg-navy-950/75">
          <table className="w-full border-collapse text-left text-xs text-slate-200">
            <thead>
              <tr className="border-b border-slate-800 bg-navy-900/90 text-slate-300">
                {headers.map((h, hi) => (
                  <th key={hi} className="px-3 py-2 font-semibold">
                    {formatInline(h, onNavigatePath)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bodyRows.map((row, ri) => (
                <tr key={ri} className="border-b border-slate-800/60 last:border-none">
                  {headers.map((_, ci) => (
                    <td key={ci} className="px-3 py-2">
                      {formatInline(row[ci] ?? "", onNavigatePath)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    } else {
      tableBuffer.forEach((rawRow, rIdx) => {
        elements.push(
          <p key={`${keyPrefix}-p-${rIdx}`} className="my-1.5 text-sm leading-relaxed text-slate-200">
            {formatInline(rawRow.trim(), onNavigatePath)}
          </p>
        );
      });
    }
    tableBuffer = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();

    if (trimmed.startsWith("```")) {
      flushBullets(`cb-${idx}`);
      flushTable(`tb-cb-${idx}`);
      if (!inCodeBlock) {
        inCodeBlock = true;
        codeLang = trimmed.slice(3).trim();
        codeLines = [];
      } else {
        elements.push(
          <CodeBlock key={`code-${idx}`} code={codeLines.join("\n")} language={codeLang} />
        );
        inCodeBlock = false;
        codeLang = "";
        codeLines = [];
      }
      return;
    }

    if (inCodeBlock) {
      codeLines.push(rawLine);
      return;
    }

    if (trimmed.startsWith("|") && trimmed.includes("|", 1)) {
      flushBullets(`tb-b-${idx}`);
      tableBuffer.push(trimmed);
      return;
    }
    flushTable(`tb-${idx}`);

    if (!trimmed) {
      flushBullets(`b-${idx}`);
      return;
    }

    if (trimmed === "---") {
      flushBullets(`hr-${idx}`);
      elements.push(<hr key={`hr-${idx}`} className="my-3 border-slate-800" />);
      return;
    }

    if (trimmed.startsWith("### ") || trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      flushBullets(`h-${idx}`);
      const clean = trimmed.replace(/^#{1,3}\s+/, "");
      elements.push(
        <h3 key={`h-${idx}`} className="mt-2 mb-1.5 text-base font-semibold text-blue-200">
          {formatInline(clean, onNavigatePath)}
        </h3>
      );
      return;
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ") || /^\d+\.\s+/.test(trimmed)) {
      const clean = trimmed.replace(/^(-|\*|\d+\.)\s+/, "");
      bulletBuffer.push(clean);
      return;
    }

    flushBullets(`p-${idx}`);
    elements.push(
      <p key={`p-${idx}`} className="my-1.5 text-sm leading-relaxed text-slate-200">
        {formatInline(trimmed, onNavigatePath)}
      </p>
    );
  });

  if (inCodeBlock && codeLines.length > 0) {
    elements.push(<CodeBlock key="code-end" code={codeLines.join("\n")} language={codeLang} />);
  }
  flushTable("tb-end");
  flushBullets("end");
  return elements;
}
