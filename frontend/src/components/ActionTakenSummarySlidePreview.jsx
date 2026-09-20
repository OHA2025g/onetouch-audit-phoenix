import React from "react";
import { cn } from "@/lib/utils";

const COLS = [
  { key: "open_prior", label: "Open from prior audit reports (A)" },
  { key: "implemented", label: "Implemented (B)" },
  { key: "not_due", label: "Not Due (C)" },
  { key: "added_current", label: "Added from current report (D)" },
];

/**
 * Sample-5 style Action taken summary for previous audit observations slide.
 */
export default function ActionTakenSummarySlidePreview({
  item,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const data = item || {};
  const resolvedSlideNo = slideNo || data.slide_no || 33;
  const rows = data.rows || [];
  const openHeader = (data.open_as_on_header || `Open as on ${data.status_as_on || "30-Mar-26"}\n(A-B-C+D)`).split("\n");
  const implemented = data.implemented_points || [];
  const notImplemented = data.not_implemented_points || [];

  return (
    <article
      className={cn("aor-action-taken-summary-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="action-taken-summary-slide-preview"
    >
      <header className="px-5 pt-4 pb-3">
        <h2 className="text-[16px] md:text-[17px] font-bold text-ink leading-snug">
          {data.slide_title || "Action taken summary for previous audit observations"}
        </h2>
      </header>

      <div className="px-5 pb-4 space-y-4 text-[12px]">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[11px] border-collapse min-w-[820px]">
            <thead>
              <tr>
                <th
                  rowSpan={2}
                  className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-left align-middle w-[22%]"
                >
                  Area
                </th>
                <th
                  colSpan={5}
                  className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center"
                >
                  {data.group_header || "Total Observations"}
                </th>
              </tr>
              <tr>
                {COLS.map((col) => (
                  <th
                    key={col.key}
                    className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center align-bottom leading-tight w-[14%]"
                  >
                    {col.label}
                  </th>
                ))}
                <th className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center align-bottom leading-tight w-[16%]">
                  {openHeader.map((line, i) => (
                    <div key={`oh-${i}`}>{line}</div>
                  ))}
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => {
                const bold = row.emphasis || String(row.area || "").trim().toLowerCase() === "total";
                return (
                  <tr key={`r-${ri}`} className={cn("bg-white", bold && "font-bold")}>
                    <td className="px-2 py-1.5 border border-[#c5d0dc]">{row.area || ""}</td>
                    {COLS.map((col) => (
                      <td key={col.key} className="px-2 py-1.5 border border-[#c5d0dc] text-center">
                        {row[col.key] || "-"}
                      </td>
                    ))}
                    <td className="px-2 py-1.5 border border-[#c5d0dc] text-center">
                      {row.open_as_on || "-"}
                    </td>
                  </tr>
                );
              })}
              {!rows.length ? (
                <tr>
                  <td colSpan={6} className="px-2 py-4 text-center text-muted-foreground">
                    No area rows
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>

        {data.annexure_note ? (
          <p className="text-[11px] text-foreground/80">{data.annexure_note}</p>
        ) : null}

        <section className="space-y-1.5">
          <div className="font-bold">
            {data.implemented_heading || "Points which are implemented"}
          </div>
          <ol className="list-decimal pl-5 space-y-1 text-foreground/90">
            {implemented.map((point, i) => (
              <li key={`imp-${i}`} className="leading-relaxed">
                {point}
              </li>
            ))}
            {!implemented.length ? (
              <li className="text-muted-foreground list-none -ml-5">No points</li>
            ) : null}
          </ol>
        </section>

        <section className="space-y-1.5">
          <div className="font-bold">
            {data.not_implemented_heading || "Points which are not implemented"}
          </div>
          <ol className="list-decimal pl-5 space-y-1 text-foreground/90">
            {notImplemented.map((point, i) => (
              <li key={`nimp-${i}`} className="leading-relaxed">
                {point}
              </li>
            ))}
            {!notImplemented.length ? (
              <li className="text-muted-foreground list-none -ml-5">No points</li>
            ) : null}
          </ol>
        </section>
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
