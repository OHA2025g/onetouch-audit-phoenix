import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, CardHeader, KpiTile, SectionHeader, RiskBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { ChartPanel } from "@/pages/kpi/ChartPanel";
import { RiskHeatmapGrid, heatmapDrillPath } from "@/components/charts";
import { ArrowLeft, Bot } from "lucide-react";

const BANDS = ["Low", "Moderate", "High", "Very High", "Critical"];

export default function HeatmapDrilldown() {
  const [searchParams, setSearchParams] = useSearchParams();
  const entity = searchParams.get("entity") || undefined;
  const band = searchParams.get("band") || undefined;
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!entity && !band) {
      setError("Select an entity and/or risk band from the heatmap.");
      setData(null);
      return;
    }
    setData(null);
    setError(null);
    const params = {};
    if (entity) params.entity = entity;
    if (band) params.band = band;
    api
      .get("/dashboard/heatmap/drill", { params })
      .then((r) => setData(r.data))
      .catch((e) => setError(e.response?.data?.detail || "Failed to load heatmap drill-down"));
  }, [entity, band]);

  const setScope = ({ entity: nextEntity, band: nextBand, clearEntity, clearBand } = {}) => {
    const next = new URLSearchParams();
    const e = clearEntity ? undefined : nextEntity !== undefined ? nextEntity : entity;
    const b = clearBand ? undefined : nextBand !== undefined ? nextBand : band;
    if (e) next.set("entity", e);
    if (b) next.set("band", b);
    if (!e && !b) {
      nav("/risk-heatmap");
      return;
    }
    setSearchParams(next, { replace: true });
  };

  const columns = useMemo(() => {
    if (!data?.drivers?.columns) return [];
    return data.drivers.columns.map((c) => ({
      key: c.key,
      label: c.label,
      align: c.align,
      sortable: true,
      render: (row) => {
        if (c.key === "risk_band") return <RiskBadge band={row.risk_band} />;
        if (c.key === "ia_remark_missing") {
          return row.ia_remark_missing ? (
            <span className="mono text-[10px] uppercase text-crit">Missing</span>
          ) : (
            <span className="mono text-[10px] uppercase text-muted-foreground">OK</span>
          );
        }
        if (c.format === "inr") return <span className="tabular-nums">{fmtINR(row[c.key])}</span>;
        if (["id", "tcode"].includes(c.key)) return <span className="mono text-[11px]">{row[c.key]}</span>;
        if (c.key === "party" || c.key === "entity_name") {
          return <span className="font-medium text-sm">{row[c.key]}</span>;
        }
        return <span className="text-sm">{row[c.key] ?? "-"}</span>;
      },
    }));
  }, [data]);

  if (error && !data) {
    return (
      <div className="space-y-4 fade-up" data-testid="heatmap-drill-error">
        <Link to="/risk-heatmap" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink">
          <ArrowLeft size={11} /> Back to Heatmap
        </Link>
        <Card className="p-8 text-center text-crit">{error}</Card>
      </div>
    );
  }
  if (!data) return <Loading />;

  const ctxRow = data.heatmap_context?.row;

  return (
    <div data-testid="heatmap-drill-page" className="space-y-6 fade-up">
      <div>
        <div className="flex flex-wrap gap-4 mb-3">
          <Link to="/risk-heatmap" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink">
            <ArrowLeft size={11} /> Heatmap
          </Link>
          <Link to="/cfo" className="mono text-[11px] uppercase text-muted-foreground hover:text-ink">
            CFO
          </Link>
        </div>
        <SectionHeader
          eyebrow="Risk Heatmap Drill"
          title={data.label}
          right={
            <div className="flex items-center gap-2">
              <Link
                to={`/agents?agent=investigate${entity ? `&entity=${encodeURIComponent(entity)}` : ""}${band ? `&band=${encodeURIComponent(band)}` : ""}`}
                className="mono text-[10px] uppercase border border-border px-2.5 py-1.5 hover:border-primary hover:text-blue-800 inline-flex items-center gap-1"
                data-testid="heatmap-investigate-agent"
              >
                <Bot size={11} /> Investigate
              </Link>
              <span className="mono text-[11px] uppercase text-muted-foreground">Entity × Band</span>
            </div>
          }
        />
        <div className="flex flex-wrap items-end gap-4 mt-2">
          <div className="text-4xl font-medium tracking-tight tabular-nums">{data.formatted_value}</div>
          <div className="mono text-[11px] uppercase text-muted-foreground">
            {data.drivers?.total_matching ?? 0} contributing parties
          </div>
        </div>
      </div>

      {/* Scope chips */}
      <div className="flex flex-wrap gap-2 items-center" data-testid="heatmap-scope-chips">
        <span className="mono text-[10px] uppercase text-muted-foreground mr-1">Scope</span>
        {data.scope?.entity && (
          <button
            type="button"
            className="mono text-[10px] uppercase px-2.5 py-1 border border-primary bg-primary/5 text-blue-800"
            onClick={() => setScope({ clearBand: true })}
            title="Keep entity, clear band"
          >
            {data.scope.entity_name || data.scope.entity} ×
          </button>
        )}
        {data.scope?.band && (
          <button
            type="button"
            className="mono text-[10px] uppercase px-2.5 py-1 border border-primary bg-primary text-primary-foreground"
            onClick={() => setScope({ clearEntity: true })}
            title="Keep band, clear entity"
          >
            {data.scope.band} ×
          </button>
        )}
        {data.scope?.entity &&
          BANDS.map((b) => (
            <button
              key={b}
              type="button"
              onClick={() => setScope({ band: b })}
              className={`mono text-[10px] uppercase px-2.5 py-1 border ${
                band === b ? "border-red-600 text-crit bg-red-50" : "border-border hover:border-primary/40"
              }`}
            >
              {b}
            </button>
          ))}
      </div>

      {data.insight_bullets?.length > 0 && (
        <Card className="p-5">
          <div className="eyebrow mb-2">Key insights</div>
          <ul className="space-y-1.5 text-sm text-foreground/80 list-disc pl-4">
            {data.insight_bullets.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
        </Card>
      )}

      {data.summary_cards?.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          {data.summary_cards.map((c) => (
            <KpiTile key={c.label} label={c.label} value={c.value} tone="ink" />
          ))}
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {(data.charts || []).map((chart) => (
          <ChartPanel
            key={chart.id}
            chart={chart}
            onEntitySelect={(code) => setScope({ entity: code })}
          />
        ))}
      </div>

      {/* Context mini row */}
      {ctxRow && (
        <Card>
          <CardHeader eyebrow="Orientation" title={`${ctxRow.entity_name || ctxRow.entity} - band row`} />
          <div className="p-3">
            <RiskHeatmapGrid
              series={[ctxRow]}
              compact
              onCellClick={(ent, b) => nav(heatmapDrillPath({ entity: ent, band: b }))}
              onEntityClick={(ent) => nav(heatmapDrillPath({ entity: ent }))}
              onBandClick={(b) => nav(heatmapDrillPath({ entity: ctxRow.entity || ctxRow.key, band: b }))}
            />
          </div>
        </Card>
      )}

      {/* Drivers */}
      <Card className="p-5">
        <CardHeader
          eyebrow="Contributors"
          title="Parties in scope"
          right={
            <span className="mono text-[10px] uppercase text-muted-foreground">
              Showing {Math.min(data.drivers?.items?.length || 0, 100)} of {data.drivers?.total_matching ?? 0}
            </span>
          }
        />
        <div className="mt-4">
          <DataTable
            testidPrefix="heatmap-drill"
            rows={data.drivers?.items || []}
            searchKeys={["party", "entity_name", "tcode", "id"]}
            columns={columns}
            onRowClick={(r) => r.href && nav(r.href)}
            initialSort={{ key: "risk_score", dir: "desc" }}
            pageSize={25}
            exportName="heatmap-drill-parties.csv"
          />
        </div>
      </Card>

      {data.related_links?.length > 0 && (
        <Card className="p-5">
          <div className="eyebrow mb-3">Related modules</div>
          <div className="flex flex-wrap gap-2">
            {data.related_links.map((l) => (
              <Link
                key={l.path}
                to={l.path}
                className="mono text-[11px] uppercase border border-border px-3 py-2 hover:border-primary hover:text-primary"
              >
                {l.label} →
              </Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
