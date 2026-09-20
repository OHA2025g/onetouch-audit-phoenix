import React from "react";
import { cn } from "@/lib/utils";

const RISK_STYLES = {
  high: { bg: "#c00000", color: "#ffffff" },
  medium: { bg: "#ffc000", color: "#111111" },
  low: { bg: "#d9d9d9", color: "#111111" },
  recommendatory: { bg: "#7030a0", color: "#ffffff" },
  informative: { bg: "#ed7d31", color: "#ffffff" },
};

function riskStyle(rating) {
  const key = String(rating || "").trim().toLowerCase();
  return RISK_STYLES[key] || { bg: "#ed7d31", color: "#ffffff" };
}

/**
 * Sample-5 style Outstanding customer due Informative slide.
 */
export default function OutstandingCustomerSlidePreview({
  item,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const data = item || {};
  const style = riskStyle(data.risk_rating || "Informative");
  const resolvedSlideNo = slideNo || data.slide_no || 21;
  const ageingRows = data.ageing_rows || [];
  const notes = data.notes || [];
  const customers = data.top_customers || [];

  return (
    <article
      className={cn("aor-outstanding-customer-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="outstanding-customer-slide-preview"
    >
      <header className="flex items-start justify-between gap-4 px-5 pt-4 pb-3">
        <h2 className="text-[17px] font-bold text-ink leading-snug max-w-[72%]">
          {data.slide_title || "Outstanding customer due"}
        </h2>
        <div className="flex flex-col items-end gap-1 shrink-0">
          {data.new_repeat ? (
            <span className="text-[12px] text-foreground/80">{data.new_repeat}</span>
          ) : null}
          <span
            className="px-3 py-0.5 text-[12px] font-semibold"
            style={{ backgroundColor: style.bg, color: style.color }}
          >
            {data.risk_rating || "Informative"}
          </span>
        </div>
      </header>

      <div className="px-5 pb-4 space-y-3 text-[12px] leading-relaxed">
        <section>
          <div className="font-bold mb-1">Background:</div>
          <div className="whitespace-pre-wrap text-foreground/90">{data.background || "—"}</div>
        </section>

        <section>
          <div className="font-bold mb-1">Information:</div>
          <div className="whitespace-pre-wrap text-foreground/90 mb-2">{data.information || "—"}</div>
          {data.ageing_unit ? (
            <div className="text-right text-[11px] font-medium mb-1">{data.ageing_unit}</div>
          ) : null}
          <div className="overflow-x-auto border border-[#1e3a5f] max-w-xl">
            <table className="w-full text-[11px] border-collapse">
              <thead>
                <tr>
                  {["Ageing (in days)", "Total amount", "% of total outstanding"].map((h) => (
                    <th
                      key={h}
                      className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-center"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {ageingRows.map((row, i) => (
                  <tr key={`age-${i}`} className="bg-white">
                    <td className={cn("px-2 py-1.5 border border-[#c5d0dc]", row.emphasis && "font-bold")}>
                      {row.ageing || ""}
                    </td>
                    <td className={cn("px-2 py-1.5 border border-[#c5d0dc] text-center", row.emphasis && "font-bold")}>
                      {row.amount || ""}
                    </td>
                    <td className={cn("px-2 py-1.5 border border-[#c5d0dc] text-center", row.emphasis && "font-bold")}>
                      {row.pct || ""}
                    </td>
                  </tr>
                ))}
                {!ageingRows.length ? (
                  <tr>
                    <td colSpan={3} className="px-2 py-4 text-center text-muted-foreground">
                      No ageing rows
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </section>

        {notes.length ? (
          <section>
            <div className="font-bold mb-1">Note:</div>
            <ul className="list-disc pl-5 space-y-1 text-foreground/90">
              {notes.map((n, i) => (
                <li key={`n-${i}`} className="whitespace-pre-wrap">
                  {n}
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <section>
          <div className="overflow-x-auto border border-[#1e3a5f]">
            <table className="w-full text-[11px] border-collapse min-w-[720px]">
              <thead>
                <tr>
                  {["Unit no.", "Customer name", "₹ in crores", "CRM team remarks as on 05-Mar-26"].map((h) => (
                    <th
                      key={h}
                      className="bg-[#1e3a5f] text-white font-semibold px-2 py-1.5 border border-[#16304f] text-left"
                    >
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {customers.map((row, i) => (
                  <tr key={`c-${i}`} className="bg-white align-top">
                    <td className="px-2 py-1.5 border border-[#c5d0dc] whitespace-nowrap">{row.unit_no || ""}</td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc]">{row.customer_name || ""}</td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc] text-center whitespace-nowrap">
                      {row.amount || ""}
                    </td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc] whitespace-pre-wrap">
                      {row.remarks || ""}
                    </td>
                  </tr>
                ))}
                {!customers.length ? (
                  <tr>
                    <td colSpan={4} className="px-2 py-4 text-center text-muted-foreground">
                      No customers yet
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </section>

        {data.annexure_note ? (
          <p className="text-[12px] text-foreground/85">{data.annexure_note}</p>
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
