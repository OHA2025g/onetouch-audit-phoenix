import React from "react";
import { DonutSimple } from "@/components/charts/DonutSimple";
import { EntityHBar } from "@/components/charts/EntityHBar";
import { GroupPresentationChrome } from "./GroupPresentationChrome";

function KpisSlide({ slide }) {
  return (
    <>
      <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
        {(slide.kpis || []).map((k) => (
          <div key={k.label} className="border border-border p-2">
            <div className="text-[10px] mono uppercase text-muted-foreground">{k.label}</div>
            <div className="text-lg font-medium">{k.value}</div>
          </div>
        ))}
      </div>
      {slide.narrative ? <p className="text-sm text-muted-foreground">{slide.narrative}</p> : null}
    </>
  );
}

function TableSlide({ slide }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-border text-[10px] mono uppercase text-muted-foreground">
            {(slide.columns || []).map((c) => (
              <th key={c} className="text-left py-1 pr-2">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(slide.rows || []).slice(0, 12).map((row, i) => (
            <tr key={i} className="border-b border-border/50">
              {(row || []).map((cell, j) => (
                <td key={j} className="py-1 pr-2">{cell ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {slide.note ? <p className="text-xs text-muted-foreground mt-2">{slide.note}</p> : null}
    </div>
  );
}

function ChartsSlide({ slide }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
      {(slide.charts || []).map((ch) => (
        <div key={ch.title}>
          <div className="text-[10px] mono uppercase text-muted-foreground mb-1">{ch.title}</div>
          {ch.type === "donut" ? (
            <DonutSimple series={ch.series || []} height={200} />
          ) : (
            <EntityHBar series={ch.series || []} valueIsMoney={false} height={200} />
          )}
        </div>
      ))}
      {(slide.cross_entity_themes || []).length > 0 && (
        <div className="md:col-span-2 text-xs">
          Cross-entity: {(slide.cross_entity_themes || []).map((t) => t.theme).join(" · ")}
        </div>
      )}
    </div>
  );
}

function ObservationListSlide({ slide }) {
  return (
    <div className="space-y-2">
      {slide.summary ? (
        <div>
          <div className="text-[10px] mono uppercase text-muted-foreground">Summary</div>
          <p className="text-sm">{slide.summary}</p>
        </div>
      ) : null}
      {["implication", "root_cause_theme", "corrective_action", "current_status", "target_closure_date"].map(
        (f) =>
          slide[f] ? (
            <div key={f}>
              <div className="text-[10px] mono uppercase text-muted-foreground">{f.replace(/_/g, " ")}</div>
              <p className="text-sm">{slide[f]}</p>
            </div>
          ) : null,
      )}
      <div className="divide-y divide-border border border-border rounded">
        {(slide.items || []).slice(0, 10).map((it, i) => (
          <div key={i} className="px-2 py-1.5 text-xs flex flex-wrap gap-2">
            <span className="mono text-[10px]">{it.rating}</span>
            <span className="text-muted-foreground">{it.entity || it.theme}</span>
            <span className="flex-1">{it.title || it.theme}</span>
          </div>
        ))}
        {!(slide.items || []).length && !slide.summary ? (
          <div className="px-2 py-4 text-center text-muted-foreground text-sm">No items for this slide.</div>
        ) : null}
      </div>
    </div>
  );
}

function AnnexOpenExposureSlide({ slide }) {
  return (
    <div className="space-y-2">
      <div className="text-sm">
        Consider rows: <strong>{slide.dataset?.consider_count ?? "—"}</strong> / {slide.dataset?.row_count ?? "—"}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border text-[10px] mono uppercase">
              <th className="text-left py-1">Entity</th>
              <th className="text-left py-1">Brand</th>
              <th className="text-right py-1">Net O/s</th>
              <th className="text-left py-1 pl-2">Remarks</th>
            </tr>
          </thead>
          <tbody>
            {(slide.dataset?.top_retailers || []).slice(0, 12).map((r, i) => (
              <tr key={i} className="border-b border-border/50">
                <td className="py-1 pr-2">{r.entity}</td>
                <td className="py-1 pr-2">{r.brand}</td>
                <td className="py-1 text-right mono">{r.net_os ?? "—"}</td>
                <td className="py-1 pl-2 text-muted-foreground">{r.group_ia_remarks}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {slide.note ? <p className="text-xs text-muted-foreground">{slide.note}</p> : null}
    </div>
  );
}

/** Renders a composed presentation slide by kind. */
export function PresentationSlidePreview({ slide }) {
  const kind = slide?.kind;
  let body = null;
  switch (kind) {
    case "kpis":
      body = <KpisSlide slide={slide} />;
      break;
    case "table":
      body = <TableSlide slide={slide} />;
      break;
    case "charts":
      body = <ChartsSlide slide={slide} />;
      break;
    case "observation_list":
    case "unique_detail":
      body = <ObservationListSlide slide={slide} />;
      break;
    case "annex_open_exposure":
      body = <AnnexOpenExposureSlide slide={slide} />;
      break;
    case "placeholder":
      body = <p className="text-sm text-muted-foreground">{slide.note}</p>;
      break;
    default:
      body = slide?.note ? (
        <p className="text-sm text-muted-foreground">{slide.note}</p>
      ) : (
        <p className="text-sm text-muted-foreground">{kind || "slide"}</p>
      );
      break;
  }
  return (
    <div data-testid={`pres-slide-${slide?.id || "unknown"}`}>
      <GroupPresentationChrome title={slide?.title} kind={kind}>
        {body}
      </GroupPresentationChrome>
    </div>
  );
}
