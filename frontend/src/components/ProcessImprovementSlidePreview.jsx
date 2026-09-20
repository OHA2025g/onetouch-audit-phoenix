import React from "react";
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
  return RISK_STYLES[key] || { bg: "#7030a0", color: "#ffffff" };
}

/**
 * Sample-5 style Process Improvement Opportunities slide
 * (Area | Audit Remarks | Management response).
 */
export default function ProcessImprovementSlidePreview({
  item,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const data = item || {};
  const style = riskStyle(data.risk_rating || "Recommendatory");
  const resolvedSlideNo = slideNo || data.slide_no || 20;

  return (
    <article
      className={cn("aor-pio-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="process-improvement-slide-preview"
    >
      <header className="flex items-start justify-between gap-4 px-5 pt-4 pb-3">
        <h2 className="text-[18px] font-bold text-ink leading-snug max-w-[70%]">
          {data.slide_title || "Process Improvement Opportunities"}
        </h2>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <span
            className="px-3 py-0.5 text-[12px] font-semibold"
            style={{ backgroundColor: style.bg, color: style.color }}
          >
            {data.risk_rating || "Recommendatory"}
          </span>
          {data.new_repeat ? (
            <span className="text-[12px] text-foreground/80">{data.new_repeat}</span>
          ) : null}
        </div>
      </header>

      <div className="px-4 pb-4">
        <div className="overflow-x-auto border border-[#1e3a5f]">
          <table className="w-full text-[12px] border-collapse min-w-[760px]">
            <thead>
              <tr>
                {["Area", "Audit Remarks", "Management response"].map((h) => (
                  <th
                    key={h}
                    className="bg-[#1e3a5f] text-white font-semibold px-3 py-2 border border-[#16304f] text-left"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr className="bg-white align-top">
                <td className="px-3 py-3 border border-[#c5d0dc] w-[110px] font-medium">
                  {data.area || "—"}
                </td>
                <td className="px-3 py-3 border border-[#c5d0dc] w-[48%]">
                  {data.headline ? (
                    <div className="font-bold mb-2 leading-snug">{data.headline}</div>
                  ) : null}
                  <div className="font-bold mb-1">Background:</div>
                  <div className="leading-relaxed whitespace-pre-wrap mb-3 text-foreground/90">
                    {data.background || "—"}
                  </div>
                  <div className="font-bold mb-1">Recommendation:</div>
                  <div className="leading-relaxed whitespace-pre-wrap text-foreground/90">
                    {data.recommendation || "—"}
                  </div>
                </td>
                <td className="px-3 py-3 border border-[#c5d0dc] w-[36%]">
                  <div className="leading-relaxed whitespace-pre-wrap min-h-[8rem]">
                    {data.management_response || "—"}
                  </div>
                  {(data.person_responsible || data.target_date) ? (
                    <div className="mt-4 px-3 py-2 bg-[#dce8f5] border border-[#b8cce0] text-[11px] space-y-0.5">
                      {data.person_responsible ? (
                        <div>
                          <span className="font-bold">Person Responsible:</span> {data.person_responsible}
                        </div>
                      ) : null}
                      {data.target_date ? (
                        <div>
                          <span className="font-bold">Target date:</span> {data.target_date}
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                </td>
              </tr>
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
