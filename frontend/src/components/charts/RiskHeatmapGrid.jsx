import React from "react";

const DEFAULT_BANDS = ["Low", "Moderate", "High", "Very High", "Critical"];

/**
 * Interactive Entity × Risk Band matrix.
 * - Cell click when count > 0 → onCellClick(entityCode, band)
 * - Entity label → onEntityClick(entityCode)
 * - Band header → onBandClick(band)
 */
export function RiskHeatmapGrid({
  series = [],
  bands = DEFAULT_BANDS,
  onCellClick,
  onEntityClick,
  onBandClick,
  showTotal = false,
  interactive = true,
  compact = false,
}) {
  const pad = compact ? "px-2 py-0.5" : "px-2 py-1";

  return (
    <div className="overflow-x-auto">
      <table className="tbl">
        <thead>
          <tr>
            <th className="text-left">Entity</th>
            {bands.map((b) => (
              <th key={b}>
                {interactive && onBandClick ? (
                  <button
                    type="button"
                    className="mono text-[10px] uppercase tracking-wide hover:text-primary hover:underline"
                    onClick={() => onBandClick(b)}
                    data-testid={`heatmap-band-${b.replace(/\s+/g, "-").toLowerCase()}`}
                  >
                    {b}
                  </button>
                ) : (
                  b
                )}
              </th>
            ))}
            {showTotal && <th>Total</th>}
          </tr>
        </thead>
        <tbody>
          {series.map((r) => {
            const entityKey = r.key || r.entity;
            const total = bands.reduce((a, b) => a + (r[b] || 0), 0);
            return (
              <tr key={entityKey}>
                <td className="font-medium text-left">
                  {interactive && onEntityClick ? (
                    <button
                      type="button"
                      className="text-left hover:text-primary hover:underline"
                      onClick={() => onEntityClick(entityKey)}
                      data-testid={`heatmap-entity-${entityKey}`}
                    >
                      {r.entity_name || r.entity}
                    </button>
                  ) : (
                    r.entity_name || r.entity
                  )}
                </td>
                {bands.map((b, i) => {
                  const v = r[b] || 0;
                  const heatClass = `heat-${Math.min(i, 4)}`;
                  const clickable = interactive && onCellClick && v > 0;
                  return (
                    <td key={b} className="text-center tabular-nums">
                      {clickable ? (
                        <button
                          type="button"
                          className={`inline-block ${pad} mono text-[11px] ${heatClass} cursor-pointer hover:ring-1 hover:ring-primary/40`}
                          onClick={() => onCellClick(entityKey, b)}
                          data-testid={`heatmap-cell-${entityKey}-${b.replace(/\s+/g, "-").toLowerCase()}`}
                        >
                          {v}
                        </button>
                      ) : (
                        <span className={`inline-block ${pad} mono text-[11px] ${v ? heatClass : "text-muted-foreground/50"}`}>
                          {v}
                        </span>
                      )}
                    </td>
                  );
                })}
                {showTotal && <td className="tabular-nums font-medium">{total}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function heatmapDrillPath({ entity, band } = {}) {
  const params = new URLSearchParams();
  if (entity) params.set("entity", entity);
  if (band) params.set("band", band);
  const qs = params.toString();
  return qs ? `/risk-heatmap/drill?${qs}` : "/risk-heatmap";
}
