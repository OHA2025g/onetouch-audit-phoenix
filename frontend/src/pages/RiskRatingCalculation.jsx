import React, { useCallback, useEffect, useMemo, useState } from "react";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, PageHeader, SecondaryButton, KpiTile } from "@/components/Atoms";
import { StatusBanner } from "@/components/kit";
import { Loading } from "@/components/Loading";
import { DonutSimple } from "@/components/charts/DonutSimple";
import { toast } from "sonner";
import { RefreshCw } from "lucide-react";

function ScoreCell({ value }) {
  if (value === null || value === undefined || value === "") return "—";
  return value;
}

function ScoreTable({ rows, columns }) {
  return (
    <div className="overflow-x-auto">
      <table className="tbl text-sm">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} className={col.align === "right" ? "text-right" : "text-left"}>{col.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={`${row.entity}-${row.mall}-${row.unit}-${row.period}-${row.source}-${index}`}>
              {columns.map((col) => (
                <td key={col.key} className={`${col.align === "right" ? "text-right mono" : "text-left"} ${col.className || ""}`}>
                  {col.render ? col.render(row) : (row[col.key] || "—")}
                </td>
              ))}
            </tr>
          ))}
          {!rows.length && (
            <tr>
              <td colSpan={columns.length} className="py-8 text-center text-sm text-muted-foreground">
                No rated observations yet. Add risk ratings on audit observations or upload a prior-year report.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export default function RiskRatingCalculation() {
  const [board, setBoard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [unit, setUnit] = useState("");
  const [period, setPeriod] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/operations/risk-rating");
      setBoard(data);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to calculate risk ratings"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const periods = useMemo(() => {
    const set = new Set((board?.by_entity || []).map((row) => row.period).filter(Boolean));
    return [...set];
  }, [board]);

  const units = useMemo(() => {
    const set = new Set((board?.by_unit || []).map((row) => row.unit).filter(Boolean));
    return [...set];
  }, [board]);

  const entityRows = useMemo(() => {
    return (board?.by_entity || []).filter((row) => {
      if (unit && row.unit !== unit) return false;
      if (period && row.period !== period) return false;
      return true;
    });
  }, [board, unit, period]);

  const entityColumns = [
    { key: "entity", label: "Entity" },
    { key: "mall", label: "Mall / location" },
    { key: "unit", label: "Business unit" },
    { key: "period", label: "Period" },
    { key: "source", label: "Source", render: (row) => (row.source === "prior_report" ? "Prior year" : "Current report") },
    { key: "high", label: "High", align: "right", render: (row) => row.counts_by_rating?.High ?? 0 },
    { key: "medium", label: "Medium", align: "right", render: (row) => row.counts_by_rating?.Medium ?? 0 },
    { key: "low", label: "Low", align: "right", render: (row) => row.counts_by_rating?.Low ?? 0 },
    { key: "process_score", label: "Process", align: "right", render: (row) => <ScoreCell value={row.process_score} /> },
    { key: "action_score", label: "Action", align: "right", render: (row) => <ScoreCell value={row.action_score} /> },
    { key: "total_score", label: "Score", align: "right", render: (row) => <ScoreCell value={row.total_score} /> },
    { key: "overall_rating", label: "Overall rating", render: (row) => row.overall_rating || "—" },
  ];

  if (loading && !board) return <Loading />;

  const method = board?.method || {};

  return (
    <div className="space-y-6 fade-up" data-testid="risk-rating-calculation">
      <PageHeader
        eyebrow="Operational Work · Audit pipeline"
        title="Automated Risk Rating Calculation"
        subtitle="Overall audit score and tier for each mall, entity, and business unit from observation risk ratings."
        right={
          <SecondaryButton type="button" onClick={load}>
            <RefreshCw size={14} /> Recalculate
          </SecondaryButton>
        }
      />
      <StatusBanner tone="info" title="Method">
        Scores roll up High/Medium/Low observation ratings into entity, mall, and unit tiers.
      </StatusBanner>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiTile label="Rated observations" value={String(board?.observation_count ?? 0)} tone="ink" />
        <KpiTile label="Entity scores" value={String(board?.entity_count ?? 0)} tone="ink" />
        <KpiTile label="Average score" value={board?.average_total == null ? "—" : String(board.average_total)} tone="ink" />
        <KpiTile label="Process / action max" value={`${method.process_max ?? 85} + ${method.action_max ?? 15}`} tone="ink" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Card className="p-4 lg:col-span-1">
          <CardHeader eyebrow="Rating" title="Tier mix" />
          <DonutSimple series={board?.tier_counts || []} height={220} />
        </Card>
        <Card className="p-4 lg:col-span-2 space-y-2">
          <CardHeader eyebrow="Method" title="How the score is calculated" />
          <p className="text-sm text-muted-foreground px-5 py-3 leading-relaxed">{method.summary}</p>
          <div className="px-5 pb-4 text-xs text-muted-foreground">
            Weights: High 5, Medium 3, Low 1, Recommendatory 0.5, Informative 0.5.
            Tier 1 from {method.tier_cutoffs?.tier1 ?? 90}, Tier 2 from {method.tier_cutoffs?.tier2 ?? 80}, Tier 3 from {method.tier_cutoffs?.tier3 ?? 70}.
          </div>
        </Card>
      </div>

      <Card className="p-4 space-y-3">
        <CardHeader
          eyebrow="Entity and mall"
          title="Score by mall / entity"
          right={
            <div className="flex flex-wrap gap-2">
              <select className="border border-border bg-background px-2 py-1 text-xs" value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="">All units</option>
                {units.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
              <select className="border border-border bg-background px-2 py-1 text-xs" value={period} onChange={(e) => setPeriod(e.target.value)}>
                <option value="">All periods</option>
                {periods.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </div>
          }
        />
        <ScoreTable rows={entityRows} columns={entityColumns} />
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="p-4 space-y-3">
          <CardHeader eyebrow="Business unit" title="Score by business unit" />
          <ScoreTable
            rows={board?.by_unit || []}
            columns={[
              { key: "unit", label: "Business unit" },
              { key: "observation_count", label: "Observations", align: "right" },
              { key: "process_score", label: "Process", align: "right", render: (row) => <ScoreCell value={row.process_score} /> },
              { key: "action_score", label: "Action", align: "right", render: (row) => <ScoreCell value={row.action_score} /> },
              { key: "total_score", label: "Score", align: "right", render: (row) => <ScoreCell value={row.total_score} /> },
              { key: "overall_rating", label: "Overall rating" },
            ]}
          />
        </Card>
        <Card className="p-4 space-y-3">
          <CardHeader eyebrow="Mall" title="Score by mall" />
          <ScoreTable
            rows={board?.by_mall || []}
            columns={[
              { key: "mall", label: "Mall" },
              { key: "unit", label: "Unit" },
              { key: "observation_count", label: "Observations", align: "right" },
              { key: "total_score", label: "Score", align: "right", render: (row) => <ScoreCell value={row.total_score} /> },
              { key: "overall_rating", label: "Overall rating" },
            ]}
          />
        </Card>
      </div>
    </div>
  );
}
