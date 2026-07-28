import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, CardHeader, KpiTile, SectionHeader, RiskBadge, SeverityBadge, StatusPill, SLAIndicator } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { ArrowLeft, ChevronDown, ChevronRight, Bot } from "lucide-react";
import FinancialBridgeView from "@/pages/kpi/FinancialBridgeView";
import AgeingConcentrationView from "@/pages/kpi/AgeingConcentrationView";
import RiskIntelligenceView from "@/pages/kpi/RiskIntelligenceView";
import WorkflowSlaView from "@/pages/kpi/WorkflowSlaView";

function formatCell(col, row) {
  const v = row[col.key];
  if (col.format === "inr") return fmtINR(v);
  if (typeof v === "boolean") return v ? "Yes" : "No";
  return v ?? "-";
}

function ArchetypeView({ data, onEntitySelect }) {
  switch (data.archetype) {
    case "financial_bridge":
      return <FinancialBridgeView data={data} onEntitySelect={onEntitySelect} />;
    case "ageing":
      return <AgeingConcentrationView data={data} onEntitySelect={onEntitySelect} />;
    case "risk":
      return <RiskIntelligenceView data={data} onEntitySelect={onEntitySelect} />;
    case "workflow":
      return <WorkflowSlaView data={data} onEntitySelect={onEntitySelect} />;
    default:
      return (
        <Card className="p-6 text-sm text-muted-foreground">
          No archetype view for {data.archetype || "unknown"}.
        </Card>
      );
  }
}

export default function KpiDrilldown() {
  const { kpiKey } = useParams();
  const nav = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const entity = searchParams.get("entity") || undefined;
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [methodOpen, setMethodOpen] = useState(false);

  useEffect(() => {
    setData(null);
    setError(null);
    const params = {};
    if (entity) params.entity = entity;
    api.get(`/dashboard/kpi/${kpiKey}`, { params })
      .then((r) => setData(r.data))
      .catch((e) => setError(e.response?.data?.detail || "Failed to load KPI drill-down"));
  }, [kpiKey, entity]);

  const setEntity = (code) => {
    const next = new URLSearchParams(searchParams);
    if (!code || code === entity) next.delete("entity");
    else next.set("entity", code);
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
        if (c.key === "severity") return <SeverityBadge sev={row.severity} />;
        if (c.key === "status") return <StatusPill status={row.status} />;
        if (c.key === "ia_remark_missing") {
          return row.ia_remark_missing
            ? <span className="mono text-[10px] uppercase text-crit">Missing</span>
            : <span className="mono text-[10px] uppercase text-muted-foreground">OK</span>;
        }
        if (c.key === "sla_consumed_pct") {
          return <SLAIndicator pct={row.sla_consumed_pct} escalation={row.escalation_level} />;
        }
        if (c.format === "inr") return <span className="tabular-nums">{fmtINR(row[c.key])}</span>;
        if (c.key === "aged_pct") return <span className="mono text-[11px]">{row.aged_pct}%</span>;
        if (["id", "tcode", "escalation_level", "priority", "department"].includes(c.key)) {
          return <span className="mono text-[11px]">{row[c.key]}</span>;
        }
        if (c.key === "party" || c.key === "entity_name") {
          return <span className="font-medium text-sm">{row[c.key]}</span>;
        }
        return <span className="text-sm">{formatCell(c, row)}</span>;
      },
    }));
  }, [data]);

  if (error) {
    return (
      <div className="space-y-4 fade-up" data-testid="kpi-drill-error">
        <Link to="/cfo" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink">
          <ArrowLeft size={11} /> Back to CFO
        </Link>
        <Card className="p-8 text-center text-crit">{error}</Card>
      </div>
    );
  }
  if (!data) return <Loading />;

  const entities = data.filters?.entities || [];

  return (
    <div data-testid={`kpi-drill-${kpiKey}`} className="space-y-6 fade-up">
      <div>
        <Link to="/cfo" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink mb-3">
          <ArrowLeft size={11} /> Back to CFO Command Center
        </Link>
        <SectionHeader
          eyebrow={`KPI Deep Dive · ${data.archetype?.replace(/_/g, " ") || ""}`}
          title={data.label}
          right={
            <div className="flex items-center gap-2">
              <Link
                to={`/agents?agent=investigate&kpi_key=${encodeURIComponent(kpiKey)}${entity ? `&entity=${encodeURIComponent(entity)}` : ""}`}
                className="mono text-[10px] uppercase border border-border px-2.5 py-1.5 hover:border-primary hover:text-blue-800 inline-flex items-center gap-1"
                data-testid="kpi-investigate-agent"
              >
                <Bot size={11} /> Investigate
              </Link>
              <span className="mono text-[11px] uppercase text-muted-foreground">{data.kpi_key}</span>
            </div>
          }
        />
        <div className="flex flex-wrap items-end gap-4 mt-2">
          <div className="text-4xl font-medium tracking-tight tabular-nums">{data.formatted_value}</div>
          {data.subtitle && <div className="mono text-sm text-muted-foreground">{data.subtitle}</div>}
          {data.drivers?.total_matching != null && (
            <div className="mono text-[11px] uppercase text-muted-foreground">
              {data.drivers.total_matching} contributing rows
              {entity ? " · filtered" : ""}
            </div>
          )}
        </div>
      </div>

      {/* Entity filter chips */}
      {entities.length > 0 && (
        <div className="flex flex-wrap gap-2 items-center" data-testid="kpi-entity-filters">
          <span className="mono text-[10px] uppercase text-muted-foreground mr-1">Entity</span>
          <button
            type="button"
            onClick={() => setEntity(null)}
            className={`mono text-[10px] uppercase px-2.5 py-1 border ${!entity ? "border-primary bg-primary text-primary-foreground" : "border-border hover:border-primary/40"}`}
          >
            All
          </button>
          {entities.map((e) => (
            <button
              key={e.key}
              type="button"
              onClick={() => setEntity(e.key)}
              className={`mono text-[10px] uppercase px-2.5 py-1 border ${entity === e.key ? "border-primary bg-primary/5 text-blue-800" : "border-border hover:border-primary/40"}`}
            >
              {(e.label || e.key).replace(/^(Phoenix |Palladium |The )/, "").slice(0, 18)}
            </button>
          ))}
        </div>
      )}

      {/* Insights */}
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

      {/* Summary cards */}
      {data.summary_cards?.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {data.summary_cards.slice(0, 8).map((c) => (
            <KpiTile key={c.label} label={c.label} value={c.value} tone="ink" />
          ))}
        </div>
      )}

      {/* Archetype charts */}
      <ArchetypeView data={data} onEntitySelect={setEntity} />

      {/* Methodology - collapsed by default */}
      <Card>
        <button
          type="button"
          className="w-full flex items-center justify-between p-4 text-left"
          onClick={() => setMethodOpen((v) => !v)}
          data-testid="kpi-methodology-toggle"
        >
          <div>
            <div className="eyebrow">How this is calculated</div>
            <div className="font-medium text-sm">Methodology</div>
          </div>
          {methodOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </button>
        {methodOpen && (
          <div className="px-5 pb-5 grid grid-cols-1 md:grid-cols-2 gap-4 border-t border-border pt-4">
            {[
              ["Excel / Source", data.methodology?.source],
              ["Fields used", data.methodology?.fields],
              ["Calculation", data.methodology?.formula],
              ["Meaning", data.methodology?.meaning],
            ].map(([label, value]) => (
              <div key={label} className="border border-border px-4 py-3 bg-secondary/40">
                <div className="mono text-[10px] uppercase text-muted-foreground mb-1">{label}</div>
                <div className="text-sm text-foreground leading-relaxed">{value}</div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Breakdown tables (compact) */}
      {(data.breakdowns || []).length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {(data.breakdowns || []).map((b) => (
            <Card key={b.id}>
              <CardHeader eyebrow="Breakdown" title={b.title} />
              <div className="overflow-x-auto max-h-[280px] overflow-y-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="text-left">Name</th>
                      <th>Value</th>
                      <th>Count</th>
                      <th>Share</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(b.rows || []).slice(0, 20).map((r) => (
                      <tr
                        key={r.key}
                        className={b.id === "by_entity" ? "cursor-pointer hover:bg-secondary/60" : undefined}
                        onClick={() => b.id === "by_entity" && setEntity(r.key)}
                      >
                        <td className="text-left font-medium">{r.label}</td>
                        <td className="tabular-nums">
                          {typeof r.amount === "number" && r.amount >= 1000 ? fmtINR(r.amount) : r.amount}
                        </td>
                        <td className="tabular-nums">{r.count}</td>
                        <td className="mono text-[11px]">{r.share_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Drivers */}
      <Card className="p-5">
        <CardHeader
          eyebrow="Contributors"
          title={`Top drivers · ${data.drivers?.row_type || "rows"}`}
          right={
            <span className="mono text-[10px] uppercase text-muted-foreground">
              Showing {Math.min(data.drivers?.items?.length || 0, 100)} of {data.drivers?.total_matching ?? 0}
            </span>
          }
        />
        <div className="mt-4">
          <DataTable
            testidPrefix={`kpi-${kpiKey}`}
            rows={data.drivers?.items || []}
            searchKeys={["party", "entity_name", "id", "tcode", "title", "control_title", "department"]}
            columns={columns}
            onRowClick={(r) => r.href && nav(r.href)}
            initialSort={{ key: "amount", dir: "desc" }}
            pageSize={25}
            exportName={`kpi-${kpiKey}-drivers.csv`}
          />
        </div>
      </Card>

      {/* Related links */}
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
