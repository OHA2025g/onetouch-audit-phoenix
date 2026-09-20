import React, { useMemo } from "react";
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
  return RISK_STYLES[key] || { bg: "#ffc000", color: "#111111" };
}

function toNum(value) {
  const n = Number(String(value ?? "").replace(/,/g, "").trim());
  return Number.isFinite(n) ? n : 0;
}

function formatAmt(n) {
  if (!n && n !== 0) return "";
  const rounded = Math.round(n * 100) / 100;
  return String(rounded);
}

function sumAmounts(rows, key) {
  return (rows || []).reduce((acc, row) => acc + toNum(row?.[key]), 0);
}

/**
 * Sample-5 style Unadjusted vendor advances slide (multi-table).
 */
export default function VendorAdvancesSlidePreview({
  item,
  auditor = "N.A. Shah Associates LLP",
  slideNo,
  className,
}) {
  const data = item || {};
  const style = riskStyle(data.risk_rating || "Medium");
  const resolvedSlideNo = slideNo || data.slide_no || 24;
  const tables = data.tables || [];

  const resolvedTables = useMemo(
    () =>
      tables.map((table) => {
        const rows = table.rows || [];
        const totalAmount = table.total_amount || formatAmt(sumAmounts(rows, "amount"));
        const totalLast = table.total_amount_last || formatAmt(sumAmounts(rows, "amount_last"));
        return { ...table, rows, totalAmount, totalLast };
      }),
    [tables],
  );

  return (
    <article
      className={cn("aor-vendor-advances-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="vendor-advances-slide-preview"
    >
      <header className="flex items-start justify-between gap-4 px-5 pt-4 pb-3">
        <h2 className="text-[16px] md:text-[17px] font-bold text-ink leading-snug max-w-[68%]">
          {data.slide_title || "Unadjusted vendor advances"}
        </h2>
        <div className="flex flex-col items-end gap-1 shrink-0 text-right">
          {data.risk_category ? (
            <span className="text-[11px] text-foreground/80">{data.risk_category}</span>
          ) : null}
          <span
            className="px-3 py-0.5 text-[12px] font-semibold"
            style={{ backgroundColor: style.bg, color: style.color }}
          >
            {data.risk_rating || "Medium"}
          </span>
          {data.new_repeat ? (
            <span className="text-[12px] text-foreground/80">{data.new_repeat}</span>
          ) : null}
        </div>
      </header>

      <div className="px-5 pb-4 space-y-5 text-[12px]">
        {data.amount_unit ? (
          <div className="text-right text-[11px] font-medium">{data.amount_unit}</div>
        ) : null}

        {resolvedTables.map((table, ti) => (
          <section key={`tbl-${ti}`} className="space-y-2">
            {table.heading ? (
              <p className="leading-relaxed text-foreground/90 whitespace-pre-wrap">{table.heading}</p>
            ) : null}
            <div className="overflow-x-auto border border-[#1e3a5f]">
              <table className="w-full text-[11px] border-collapse min-w-[760px]">
                <thead>
                  <tr>
                    {[
                      "Vendor Name",
                      "Ageing",
                      "Advance amount",
                      "Advance amount as per last report",
                      "Nature of advance",
                    ].map((h) => (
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
                  {(table.rows || []).map((row, ri) => (
                    <tr key={`r-${ti}-${ri}`} className="bg-white align-top">
                      <td className="px-2 py-1.5 border border-[#c5d0dc]">{row.vendor_name || ""}</td>
                      <td className="px-2 py-1.5 border border-[#c5d0dc]">{row.ageing || ""}</td>
                      <td className="px-2 py-1.5 border border-[#c5d0dc] text-center whitespace-nowrap">
                        {row.amount || ""}
                      </td>
                      <td className="px-2 py-1.5 border border-[#c5d0dc] text-center whitespace-nowrap">
                        {row.amount_last || ""}
                      </td>
                      <td className="px-2 py-1.5 border border-[#c5d0dc] whitespace-pre-wrap">
                        {row.nature || ""}
                      </td>
                    </tr>
                  ))}
                  <tr className="bg-white font-bold">
                    <td className="px-2 py-1.5 border border-[#c5d0dc]" colSpan={2}>
                      Total
                    </td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc] text-center">{table.totalAmount}</td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc] text-center">{table.totalLast}</td>
                    <td className="px-2 py-1.5 border border-[#c5d0dc]" />
                  </tr>
                  {!(table.rows || []).length ? (
                    <tr>
                      <td colSpan={5} className="px-2 py-4 text-center text-muted-foreground font-normal">
                        No vendor rows
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          </section>
        ))}

        {!resolvedTables.length ? (
          <div className="text-sm text-muted-foreground py-8 text-center">No tables yet</div>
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
