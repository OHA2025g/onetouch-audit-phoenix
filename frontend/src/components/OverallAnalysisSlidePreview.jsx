import React, { useMemo } from "react";
import { cn } from "@/lib/utils";

const RISK_HEADERS = [
  { key: "high", label: "High", bg: "#c00000", color: "#ffffff" },
  { key: "medium", label: "Medium", bg: "#ffc000", color: "#111111" },
  { key: "low", label: "Low", bg: "#d9d9d9", color: "#111111" },
  { key: "recommendatory", label: "Recommendatory", bg: "#7030a0", color: "#ffffff" },
  { key: "informative", label: "Informative", bg: "#f4b183", color: "#111111" },
];

const ROOT_KEYS = [
  { key: "people", label: "People" },
  { key: "process", label: "Process" },
  { key: "system", label: "System" },
];

const SUM_KEYS = ["high", "medium", "low", "recommendatory", "informative", "people", "process", "system"];

function toCount(value) {
  const s = String(value ?? "").trim();
  if (!s || s === "-") return 0;
  const n = Number(s.replace(/,/g, ""));
  return Number.isFinite(n) ? n : 0;
}

function formatCount(n) {
  return n === 0 ? "-" : String(n);
}

/**
 * Sample-5 style Overall analysis slide — Risk Rating × Root Cause by Area.
 */
export default function OverallAnalysisSlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const rows = fields?.rows || [];
  const note = fields?.note || "";
  const resolvedSlideNo = slideNo || fields?.slide_no || 11;

  const totals = useMemo(() => {
    const acc = Object.fromEntries(SUM_KEYS.map((k) => [k, 0]));
    rows.forEach((row) => {
      SUM_KEYS.forEach((k) => {
        acc[k] += toCount(row[k]);
      });
    });
    return acc;
  }, [rows]);

  return (
    <article
      className={cn("aor-overall-analysis-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="overall-analysis-slide-preview"
    >
      <header className="px-5 pt-4 pb-3">
        <h2 className="text-[20px] font-bold text-ink">Overall analysis</h2>
      </header>

      <div className="px-5 pb-4 min-h-[360px]">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[12px] border-collapse min-w-[720px]">
            <thead>
              <tr>
                <th
                  rowSpan={2}
                  className="bg-white text-ink font-semibold px-3 py-2 border border-[#c5d0dc] align-middle text-left"
                >
                  Area
                </th>
                <th
                  colSpan={5}
                  className="bg-white text-ink font-semibold px-3 py-2 border border-[#c5d0dc] text-center"
                >
                  Risk Rating
                </th>
                <th
                  colSpan={3}
                  className="bg-white text-ink font-semibold px-3 py-2 border border-[#c5d0dc] text-center"
                >
                  Root Cause
                </th>
                <th
                  rowSpan={2}
                  className="bg-white text-ink font-semibold px-3 py-2 border border-[#c5d0dc] align-middle text-center whitespace-nowrap"
                >
                  Slide No.
                </th>
              </tr>
              <tr>
                {RISK_HEADERS.map((h) => (
                  <th
                    key={h.key}
                    className="font-semibold px-2 py-1.5 border border-[#c5d0dc] text-center whitespace-nowrap"
                    style={{ backgroundColor: h.bg, color: h.color }}
                  >
                    {h.label}
                  </th>
                ))}
                {ROOT_KEYS.map((h) => (
                  <th
                    key={h.key}
                    className="bg-white text-ink font-semibold px-2 py-1.5 border border-[#c5d0dc] text-center"
                  >
                    {h.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={`oa-${i}`} className="bg-white">
                  <td className="px-3 py-2 border border-[#c5d0dc] align-middle">{row.area || ""}</td>
                  {SUM_KEYS.map((k) => (
                    <td key={k} className="px-2 py-2 border border-[#c5d0dc] text-center align-middle">
                      {row[k] || "-"}
                    </td>
                  ))}
                  <td className="px-2 py-2 border border-[#c5d0dc] text-center align-middle">
                    {row.slide_ref ? (
                      <span className="text-[#0563c1] underline underline-offset-2">{row.slide_ref}</span>
                    ) : (
                      ""
                    )}
                  </td>
                </tr>
              ))}
              {rows.length ? (
                <tr className="bg-white font-bold">
                  <td className="px-3 py-2 border border-[#c5d0dc] align-middle">Total</td>
                  {SUM_KEYS.map((k) => (
                    <td key={k} className="px-2 py-2 border border-[#c5d0dc] text-center align-middle">
                      {formatCount(totals[k])}
                    </td>
                  ))}
                  <td className="px-2 py-2 border border-[#c5d0dc]" />
                </tr>
              ) : (
                <tr>
                  <td colSpan={10} className="px-3 py-6 text-center text-muted-foreground">
                    No areas yet
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {note ? (
          <p className="mt-4 text-[12px] text-foreground/85 whitespace-pre-wrap max-w-4xl">{note}</p>
        ) : null}
      </div>

      <footer className="flex items-center justify-between gap-3 px-5 py-2.5 border-t-2 border-ink text-[11px] text-muted-foreground">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 bg-[#e6b800]" />
          <span>{auditor}</span>
        </div>
        <span>Slide {resolvedSlideNo}</span>
        <span className="underline decoration-[#e6b800] decoration-2 underline-offset-4">
          For Internal Discussion Only
        </span>
      </footer>
    </article>
  );
}
