import React from "react";
import { cn } from "@/lib/utils";

const TONE_CLASS = {
  high: "bg-[#e53935] text-white",
  medium: "bg-[#f5d76e] text-ink",
  low: "bg-[#d7dde5] text-ink",
  recommendatory: "bg-[#7e57c2] text-white",
  informative: "bg-[#f0a04b] text-ink",
};

function BulletLine({ children }) {
  return (
    <div className="text-[13px] leading-relaxed text-foreground/90 flex gap-2 mb-2">
      <span className="shrink-0 mt-[0.45em] w-1.5 h-1.5 rounded-full bg-foreground/80" />
      <span>{children}</span>
    </div>
  );
}

function MiniTable({ headers, rows, renderCell }) {
  return (
    <div className="overflow-x-auto border border-[#1e3a5f] mb-4 max-w-md">
      <table className="w-full text-[12px] border-collapse">
        {headers?.length ? (
          <thead>
            <tr>
              {headers.map((h, i) => (
                <th
                  key={`h-${i}`}
                  className="bg-[#1e3a5f] text-white font-semibold text-left px-3 py-1.5 border border-[#16304f]"
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
        ) : null}
        <tbody>
          {rows.map((row, ri) => (
            <tr key={`r-${ri}`} className={ri % 2 ? "bg-[#f7f9fc]" : "bg-white"}>
              {(row.cells || []).map((cell, ci) => (
                <td key={`c-${ri}-${ci}`} className="px-3 py-1.5 border border-[#c5d0dc] align-middle">
                  {renderCell ? renderCell(cell, ci, row) : cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Sample-5 style Risk rating methodology slide preview.
 */
export default function RiskRatingSlidePreview({
  fields,
  auditor = "N.A. Shah Associates LLP",
  slideNo = 4,
  className,
}) {
  const f = fields || {};
  const ratings = f.ratings || [];
  const legends = f.legends || [];
  const categories = f.categories || [];

  return (
    <article
      className={cn("aor-risk-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="risk-rating-slide-preview"
    >
      <header className="px-5 pt-4 pb-3 border-b border-border">
        <h2 className="text-[20px] font-bold text-ink">Risk rating methodology</h2>
      </header>

      <div className="px-5 py-4 space-y-1 min-h-[420px]">
        {f.ratings_intro ? <BulletLine>{f.ratings_intro}</BulletLine> : null}
        <MiniTable
          headers={["Rating", "Indicator"]}
          rows={ratings.map((r) => ({
            tone: r.tone,
            cells: [r.rating, r.indicator],
          }))}
          renderCell={(cell, ci, row) => {
            if (ci !== 1) return cell;
            return (
              <span
                className={cn(
                  "inline-block min-w-[7.5rem] text-center px-3 py-0.5 font-semibold text-[12px]",
                  TONE_CLASS[row.tone] || TONE_CLASS.low,
                )}
              >
                {cell}
              </span>
            );
          }}
        />

        {f.legends_intro ? <BulletLine>{f.legends_intro}</BulletLine> : null}
        <MiniTable
          headers={["Other Legends", "Indicator"]}
          rows={legends.map((r) => ({ cells: [r.label, r.indicator] }))}
          renderCell={(cell, ci) => (ci === 1 ? <span className="font-semibold">{cell}</span> : cell)}
        />

        {f.methodology_note ? <BulletLine>{f.methodology_note}</BulletLine> : null}
        {f.categories_intro ? <BulletLine>{f.categories_intro}</BulletLine> : null}
        <MiniTable
          headers={null}
          rows={categories.map((r) => ({ cells: [r.category, r.description] }))}
          renderCell={(cell, ci) => (ci === 0 ? <span className="font-bold">{cell}</span> : cell)}
        />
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
