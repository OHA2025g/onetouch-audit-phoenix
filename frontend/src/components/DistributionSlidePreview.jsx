import React from "react";
import { cn } from "@/lib/utils";

/**
 * Sample-5 style Report distribution list slide.
 */
export default function DistributionSlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo = 5,
  className,
}) {
  const rows = fields?.rows || [];
  const note = fields?.note || "";

  return (
    <article
      className={cn("aor-dist-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="distribution-slide-preview"
    >
      <header className="px-5 pt-4 pb-3 border-b border-border">
        <h2 className="text-[20px] font-bold text-ink">Report distribution list</h2>
      </header>

      <div className="px-5 py-4 min-h-[360px]">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[12px] border-collapse">
            <thead>
              <tr>
                {["Report type", "Name of recipient", "Designation"].map((h) => (
                  <th
                    key={h}
                    className="bg-[#1e3a5f] text-white font-semibold text-left px-3 py-2 border border-[#16304f]"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={`r-${i}`} className={i % 2 ? "bg-[#f7f9fc]" : "bg-white"}>
                  <td className="px-3 py-2 border border-[#c5d0dc] align-top font-medium whitespace-pre-wrap">
                    {row.report_type || ""}
                  </td>
                  <td className="px-3 py-2 border border-[#c5d0dc] align-top whitespace-pre-wrap">
                    {row.recipient || ""}
                  </td>
                  <td className="px-3 py-2 border border-[#c5d0dc] align-top whitespace-pre-wrap">
                    {row.designation || ""}
                  </td>
                </tr>
              ))}
              {!rows.length ? (
                <tr>
                  <td colSpan={3} className="px-3 py-6 text-center text-muted-foreground">
                    No recipients yet
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
        {note ? (
          <p className="mt-4 text-[12px] text-foreground/85 whitespace-pre-wrap">{note}</p>
        ) : null}
      </div>

      <footer className="flex items-center justify-between gap-3 px-5 py-2.5 border-t-2 border-ink text-[11px] text-muted-foreground">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 bg-[#e6b800]" />
          <span>{auditor}</span>
        </div>
        <span>Slide {slideNo}</span>
        <span className="underline decoration-[#e6b800] decoration-2 underline-offset-4">
          For Internal Discussion Only
        </span>
      </footer>
    </article>
  );
}
