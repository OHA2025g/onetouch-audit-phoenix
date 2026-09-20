import React from "react";
import { cn } from "@/lib/utils";

/**
 * Sample-5 style Key metrics snapshot slide (Audit score table).
 */
export default function KeyMetricsSlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const rows = fields?.rows || [];
  const sectionTitle = fields?.section_title || "Audit score";
  const periodA = fields?.period_a_label || "Period A";
  const periodB = fields?.period_b_label || "Period B";
  const note = fields?.note || "";
  const resolvedSlideNo = slideNo || fields?.slide_no || 10;

  return (
    <article
      className={cn("aor-key-metrics-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="key-metrics-slide-preview"
    >
      <header className="px-5 pt-4 pb-2">
        <h2 className="text-[20px] font-bold text-ink">Key metrics snapshot</h2>
      </header>

      <div className="px-5 pb-4 min-h-[360px]">
        <h3 className="text-[15px] font-bold text-ink mb-3">{sectionTitle}</h3>
        <div className="overflow-x-auto border border-[#1e3a5f] max-w-2xl">
          <table className="w-full text-[13px] border-collapse">
            <thead>
              <tr>
                {["Particulars", periodA, periodB].map((h, i) => (
                  <th
                    key={`h-${i}`}
                    className={cn(
                      "bg-[#1e3a5f] text-white font-semibold px-3 py-2 border border-[#16304f]",
                      i === 0 ? "text-left" : "text-center",
                    )}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => {
                const emph = Boolean(row.emphasis);
                return (
                  <tr key={`km-${i}`} className="bg-white">
                    <td
                      className={cn(
                        "px-3 py-2.5 border border-[#c5d0dc] align-middle",
                        emph && "font-bold",
                      )}
                    >
                      {row.particulars || ""}
                    </td>
                    <td
                      className={cn(
                        "px-3 py-2.5 border border-[#c5d0dc] text-center align-middle",
                        emph && "font-bold",
                      )}
                    >
                      {row.period_a || ""}
                    </td>
                    <td
                      className={cn(
                        "px-3 py-2.5 border border-[#c5d0dc] text-center align-middle",
                        emph && "font-bold",
                      )}
                    >
                      {row.period_b || ""}
                    </td>
                  </tr>
                );
              })}
              {!rows.length ? (
                <tr>
                  <td colSpan={3} className="px-3 py-6 text-center text-muted-foreground">
                    No metrics yet
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
        {note ? (
          <p className="mt-4 text-[12px] text-foreground/85 whitespace-pre-wrap max-w-3xl">{note}</p>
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
