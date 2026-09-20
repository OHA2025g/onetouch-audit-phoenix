import React, { useMemo } from "react";
import { cn } from "@/lib/utils";

const CELL_KEYS = [
  "checkpoint",
  "pop_count",
  "pop_value",
  "sample_count",
  "sample_value",
  "cov_count",
  "cov_value",
];

function spanGroups(rows, key) {
  const spans = new Array(rows.length).fill(0);
  let i = 0;
  while (i < rows.length) {
    const value = (rows[i]?.[key] || "").trim();
    if (!value) {
      spans[i] = 0;
      i += 1;
      continue;
    }
    let j = i + 1;
    while (j < rows.length && !(rows[j]?.[key] || "").trim()) j += 1;
    spans[i] = j - i;
    for (let k = i + 1; k < j; k += 1) spans[k] = 0;
    i = j;
  }
  return spans;
}

/**
 * Sample-5 style Audit scope and sampling summary slide (one of 4 pages).
 */
export default function SamplingSlidePreview({
  page,
  note = "",
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const rows = page?.rows || [];
  const label = page?.label || "";
  const resolvedSlideNo = slideNo || page?.slide_no || 6;
  const title = label
    ? `Audit scope and sampling summary (${label})`
    : "Audit scope and sampling summary";

  const srSpans = useMemo(() => spanGroups(rows, "sr_no"), [rows]);
  const areaSpans = useMemo(() => spanGroups(rows, "area"), [rows]);

  return (
    <article
      className={cn("aor-sampling-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="sampling-slide-preview"
    >
      <header className="px-5 pt-4 pb-3 border-b border-border">
        <h2 className="text-[18px] font-bold text-ink">{title}</h2>
      </header>

      <div className="px-4 py-3 min-h-[360px]">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[10px] border-collapse min-w-[760px]">
            <thead>
              <tr>
                <th rowSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] align-middle w-[46px]">
                  Sr. No.
                </th>
                <th rowSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] align-middle w-[120px]">
                  Area
                </th>
                <th rowSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] align-middle text-left">
                  Checkpoints
                </th>
                <th colSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center">
                  Population
                </th>
                <th colSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center">
                  Samples
                </th>
                <th colSpan={2} className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center">
                  % coverage
                </th>
              </tr>
              <tr>
                {[
                  ["pop_c", "Count"],
                  ["pop_v", "Value (₹ in lakhs)"],
                  ["samp_c", "Count"],
                  ["samp_v", "Value (₹ in lakhs)"],
                  ["cov_c", "Count"],
                  ["cov_v", "Value"],
                ].map(([key, h]) => (
                  <th
                    key={key}
                    className="bg-[#1e3a5f] text-white font-semibold px-1.5 py-1 border border-[#16304f] text-center whitespace-nowrap"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={`samp-${i}`} className={i % 2 ? "bg-[#f7f9fc]" : "bg-white"}>
                  {srSpans[i] > 0 ? (
                    <td
                      rowSpan={srSpans[i]}
                      className="px-2 py-1.5 border border-[#c5d0dc] align-top text-center font-medium"
                    >
                      {row.sr_no}
                    </td>
                  ) : null}
                  {areaSpans[i] > 0 ? (
                    <td
                      rowSpan={areaSpans[i]}
                      className="px-2 py-1.5 border border-[#c5d0dc] align-top font-medium"
                    >
                      {row.area}
                    </td>
                  ) : null}
                  {CELL_KEYS.map((key) => (
                    <td
                      key={key}
                      className={cn(
                        "px-2 py-1.5 border border-[#c5d0dc] align-top",
                        key === "checkpoint" ? "text-left" : "text-center whitespace-nowrap",
                      )}
                    >
                      {row[key] || "-"}
                    </td>
                  ))}
                </tr>
              ))}
              {!rows.length ? (
                <tr>
                  <td colSpan={9} className="px-3 py-6 text-center text-muted-foreground">
                    No sampling rows yet
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
        {note ? (
          <p className="mt-3 text-[11px] text-foreground/85 whitespace-pre-wrap">{note}</p>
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
