import React from "react";
import { cn } from "@/lib/utils";
import { withObservationTableTotal } from "@/lib/observationTable";

/**
 * Sample-5 style observation slide preview matching Internal Audit report layout.
 */
export default function ObservationSlidePreview({ observation, className, slideNo }) {
  const obs = observation || {};
  const mr = obs.management_response || {};
  const table = Array.isArray(obs.tables) && obs.tables.length ? obs.tables[0] : obs.observation_table;
  const withTotal = withObservationTableTotal(table?.headers || [], table?.rows || []);
  const headers = withTotal.headers;
  const rows = withTotal.rows;
  const hasTable = headers.length > 0 || rows.length > 0;
  const amountNote = obs.table_amount_note || (hasTable ? "(₹ in lakhs)" : "");

  return (
    <article
      className={cn("aor-new-slide bg-white border border-border shadow-sm overflow-hidden", className)}
      data-testid="observation-slide-preview"
    >
      <header className="aor-new-slide-header flex items-start justify-between gap-4 px-5 pt-4 pb-3">
        <h2 className="text-[17px] md:text-[18px] font-bold leading-snug text-ink max-w-[70%]">
          {obs.title || "Untitled observation"}
        </h2>
        <div className="flex flex-col items-end gap-1 shrink-0 text-right">
          {obs.risk_category ? (
            <span className="text-[11px] text-foreground/80">{obs.risk_category}</span>
          ) : null}
          <div className="flex items-center gap-2">
            {obs.risk_rating ? (
              <span
                className={cn(
                  "aor-new-slide-rating px-3 py-0.5 text-[12px] font-semibold rounded-sm",
                  obs.risk_rating === "High" && "bg-rose-400 text-white",
                  obs.risk_rating === "Medium" && "bg-amber-300 text-ink",
                  obs.risk_rating === "Low" && "bg-sky-300 text-ink",
                  !["High", "Medium", "Low"].includes(obs.risk_rating) && "bg-secondary text-foreground",
                )}
              >
                {obs.risk_rating}
              </span>
            ) : null}
          </div>
          {obs.point_type ? (
            <span className="text-[11px] text-foreground/70">{obs.point_type}</span>
          ) : null}
        </div>
      </header>

      <div className="aor-new-slide-grid border-t border-border">
        <div className="aor-new-slide-col aor-new-slide-left px-4 py-3 space-y-3">
          <section>
            <div className="text-[12px] font-bold mb-1">Background:</div>
            <div className="text-[12px] leading-relaxed whitespace-pre-wrap text-foreground/90">
              {obs.background || "—"}
            </div>
          </section>
          <section>
            <div className="text-[12px] font-bold mb-1">Observation:</div>
            <div className="text-[12px] leading-relaxed whitespace-pre-wrap text-foreground/90">
              {obs.observation || "—"}
            </div>
          </section>
          {hasTable ? (
            <div className="pt-1">
              {amountNote ? (
                <div className="text-right text-[10px] text-muted-foreground mb-1">{amountNote}</div>
              ) : null}
              <div className="overflow-x-auto border border-[#1e3a5f]/table.aor-obs-table">
                <table className="aor-obs-table w-full text-[11px]">
                  <thead>
                    <tr>
                      {headers.map((h, i) => (
                        <th key={`h-${i}`}>{h || "—"}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row, ri) => {
                      const isTotal = String((row || [])[0] || "").toLowerCase() === "total";
                      return (
                        <tr key={`r-${ri}`} className={isTotal ? "aor-obs-table-total font-semibold" : undefined}>
                          {(headers.length ? headers : row || []).map((_, ci) => (
                            <td key={`c-${ri}-${ci}`}>
                              <span className="whitespace-pre-wrap">{(row || [])[ci] || ""}</span>
                            </td>
                          ))}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              {obs.observation_footnotes ? (
                <div className="mt-2 text-[10px] leading-snug whitespace-pre-wrap text-foreground/75">
                  {obs.observation_footnotes}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="aor-new-slide-col aor-new-slide-mid px-3 py-3 space-y-4 border-l border-r border-border">
          <section>
            <div className="text-[12px] font-bold mb-1.5 pb-1 border-b border-border">Root Cause</div>
            <div className="text-[12px] leading-relaxed whitespace-pre-wrap">{obs.root_cause || "—"}</div>
          </section>
          <section>
            <div className="text-[12px] font-bold mb-1.5 pb-1 border-b border-border">Implication</div>
            <div className="text-[12px] leading-relaxed whitespace-pre-wrap">{obs.implication_risk || "—"}</div>
          </section>
          <section>
            <div className="text-[12px] font-bold mb-1.5 pb-1 border-b border-border">Recommendation</div>
            <div className="text-[12px] leading-relaxed whitespace-pre-wrap">{obs.recommendation || "—"}</div>
          </section>
        </div>

        <div className="aor-new-slide-col aor-new-slide-right flex flex-col min-h-0">
          <div className="aor-new-slide-mr-head px-3 py-1.5 text-[12px] font-bold bg-[#e8eef5] border-b border-border">
            Management Response
          </div>
          <div className="px-3 py-3 space-y-3 flex-1">
            <section>
              <div className="text-[12px] font-bold mb-1">Incident Fix:</div>
              <div className="text-[12px] leading-relaxed whitespace-pre-wrap">{mr.incident_fix || "—"}</div>
            </section>
            <section>
              <div className="text-[12px] font-bold mb-1">Systemic Fix:</div>
              <div className="text-[12px] leading-relaxed whitespace-pre-wrap">{mr.systemic_fix || "—"}</div>
            </section>
          </div>
          {(mr.person_responsible || mr.target_date) ? (
            <div className="mx-3 mb-3 px-3 py-2 bg-[#dce8f5] border border-[#b8cce0] text-[11px] space-y-0.5">
              {mr.person_responsible ? (
                <div><span className="font-bold">Person Responsible:</span> {mr.person_responsible}</div>
              ) : null}
              {mr.target_date ? (
                <div><span className="font-bold">Target date:</span> {mr.target_date}</div>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>

      <footer className="aor-new-slide-footer flex items-center justify-between gap-3 px-4 py-2 border-t-[3px] border-t-ink text-[10px] text-muted-foreground">
        <span className="font-medium text-foreground/80">{obs.auditor || "N.A. Shah Associates LLP"}</span>
        <span className="mono">Slide {slideNo || obs.slide_label || obs.sr_no || "—"}</span>
        <span className="italic">For Internal Discussion Only</span>
      </footer>
      <div className="h-1 bg-warn" />
    </article>
  );
}
