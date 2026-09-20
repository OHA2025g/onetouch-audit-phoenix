import React, { useMemo } from "react";
import { cn } from "@/lib/utils";

const RISK_STYLES = {
  high: { bg: "#c00000", color: "#ffffff" },
  medium: { bg: "#ffc000", color: "#111111" },
  low: { bg: "#d9d9d9", color: "#111111" },
  recommendatory: { bg: "#7030a0", color: "#ffffff" },
  informative: { bg: "#f4b183", color: "#111111" },
};

function riskStyle(rating) {
  const key = String(rating || "").trim().toLowerCase();
  return RISK_STYLES[key] || { bg: "#ffffff", color: "#111111" };
}

function areaSpans(rows) {
  const spans = new Array(rows.length).fill(0);
  let i = 0;
  while (i < rows.length) {
    const value = (rows[i]?.area || "").trim();
    if (!value) {
      spans[i] = 0;
      i += 1;
      continue;
    }
    let j = i + 1;
    while (j < rows.length && !(rows[j]?.area || "").trim()) j += 1;
    spans[i] = j - i;
    for (let k = i + 1; k < j; k += 1) spans[k] = 0;
    i = j;
  }
  return spans;
}

/**
 * Sample-5 style Area-wise summary of observations & recommendations slide.
 */
export default function AreaWiseSummarySlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const rows = fields?.rows || [];
  const resolvedSlideNo = slideNo || fields?.slide_no || 12;
  const spans = useMemo(() => areaSpans(rows), [rows]);

  return (
    <article
      className={cn("aor-area-wise-summary-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="area-wise-summary-slide-preview"
    >
      <header className="px-5 pt-4 pb-3">
        <h2 className="text-[18px] font-bold text-ink">
          Area – wise summary of observations &amp; recommendations
        </h2>
      </header>

      <div className="px-4 pb-4 min-h-[360px]">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[11px] border-collapse min-w-[860px]">
            <thead>
              <tr>
                {[
                  ["sr", "Sr. No."],
                  ["area", "Area"],
                  ["obs", "Audit Observation"],
                  ["rc", "Root Cause"],
                  ["risk", "Risk Rating"],
                  ["nr", "New/Repeat"],
                  ["slide", "Slide No."],
                ].map(([key, label]) => (
                  <th
                    key={key}
                    className="bg-[#1e3a5f] text-white font-semibold px-2 py-2 border border-[#16304f] text-center"
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => {
                const style = riskStyle(row.risk_rating);
                return (
                  <tr key={`aws-${i}`} className="bg-white">
                    <td className="px-2 py-2 border border-[#c5d0dc] text-center align-top">
                      {row.sr_no || ""}
                    </td>
                    {spans[i] > 0 ? (
                      <td
                        rowSpan={spans[i]}
                        className="px-2 py-2 border border-[#c5d0dc] align-top font-medium"
                      >
                        {row.area}
                      </td>
                    ) : null}
                    <td className="px-2 py-2 border border-[#c5d0dc] align-top text-left">
                      {row.observation || ""}
                    </td>
                    <td className="px-2 py-2 border border-[#c5d0dc] text-center align-top whitespace-pre-wrap">
                      {row.root_cause || "-"}
                    </td>
                    <td
                      className="px-2 py-2 border border-[#c5d0dc] text-center align-middle font-medium"
                      style={{ backgroundColor: style.bg, color: style.color }}
                    >
                      {row.risk_rating || ""}
                    </td>
                    <td className="px-2 py-2 border border-[#c5d0dc] text-center align-middle">
                      {row.new_repeat || ""}
                    </td>
                    <td className="px-2 py-2 border border-[#c5d0dc] text-center align-middle">
                      {row.slide_ref ? (
                        <span className="text-[#0563c1] underline underline-offset-2">{row.slide_ref}</span>
                      ) : (
                        ""
                      )}
                    </td>
                  </tr>
                );
              })}
              {!rows.length ? (
                <tr>
                  <td colSpan={7} className="px-3 py-6 text-center text-muted-foreground">
                    No observations yet
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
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
