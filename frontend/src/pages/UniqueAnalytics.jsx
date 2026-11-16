import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, SectionHeader, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { DonutSimple } from "@/components/charts/DonutSimple";
import { EntityHBar } from "@/components/charts/EntityHBar";
import { ParetoBar } from "@/components/charts/ParetoBar";
import { RiskHeatmapGrid } from "@/components/charts/RiskHeatmapGrid";
import { toast } from "sonner";
import { ArrowLeft, RefreshCw, ListChecks } from "lucide-react";

export default function UniqueAnalytics() {
  const [dashboard, setDashboard] = useState(null);
  const [drill, setDrill] = useState(null);
  const [loading, setLoading] = useState(true);
  const [unit, setUnit] = useState("");
  const [packs, setPacks] = useState([]);
  const [packId, setPackId] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      try {
        await api.post("/unique-observations/ensure-sample");
      } catch { /* optional */ }
      const { data: plist } = await api.get("/unique-observations/packs");
      const list = plist.items || [];
      setPacks(list);
      const id = packId || list[0]?.id || "";
      if (id && !packId) setPackId(id);
      const { data } = await api.get("/unique-observations/dashboard", {
        params: { pack_id: id || undefined, unit: unit || undefined },
      });
      setDashboard(data);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load analytics"));
    } finally {
      setLoading(false);
    }
  }, [packId, unit]);

  useEffect(() => {
    load();
  }, [load]);

  const openDrill = async (params) => {
    try {
      const { data } = await api.get("/unique-observations/drill", {
        params: { pack_id: packId || undefined, ...params },
      });
      setDrill(data);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Drill-down failed"));
    }
  };

  const totals = dashboard?.totals || {};
  const ratingSeries = (dashboard?.by_rating || []).map((r) => ({
    name: r.rating,
    value: r.total,
    key: r.rating,
  }));
  const unitSeries = (dashboard?.by_unit || []).map((r) => ({
    name: r.unit,
    value: r.total,
    key: r.unit,
  }));
  const themeSeries = (dashboard?.by_theme || []).slice(0, 12).map((t) => ({
    name: (t.theme || "").slice(0, 28),
    value: t.observation_count,
    key: t.theme,
  }));
  const heat = dashboard?.heatmap_matrix || { bands: [], series: [] };

  return (
    <div className="space-y-6 fade-up" data-testid="unique-analytics">
      <SectionHeader
        eyebrow="Agentic AI Reporting"
        title="Unique Observation Analytics"
        subtitle="Business-wise summaries, risk distribution, area concentration, and cross-entity themes — drill into underlying observations."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to="/reporting/unique-observations">
              <ArrowLeft size={14} /> Registry
            </SecondaryButton>
            <SecondaryButton type="button" onClick={load}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
          </div>
        }
      />

      {loading || !dashboard ? (
        <Loading />
      ) : (
        <>
          <div className="flex flex-wrap gap-2 items-center">
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm"
              value={packId}
              onChange={(e) => setPackId(e.target.value)}
            >
              {packs.map((p) => (
                <option key={p.id} value={p.id}>{p.period || p.id}</option>
              ))}
            </select>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm"
              value={unit}
              onChange={(e) => setUnit(e.target.value)}
            >
              <option value="">All units</option>
              {(dashboard.by_unit || []).map((u) => (
                <option key={u.unit} value={u.unit}>{u.unit}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <KpiTile label="Observations" value={String(totals.observations || 0)} tone="ink" />
            <KpiTile label="Themes" value={String(totals.themes || 0)} tone="ink" />
            <KpiTile label="Cross-entity" value={String(totals.cross_entity_themes || 0)} tone="ink" />
            <KpiTile label="Entities" value={String(totals.entities || 0)} tone="ink" />
            <KpiTile label="Units" value={String(totals.units || 0)} tone="ink" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-4">
              <CardHeader eyebrow="Distribution" title="Risk rating" />
              <DonutSimple series={ratingSeries} />
            </Card>
            <Card className="p-4">
              <CardHeader eyebrow="Business" title="Unique observations by unit" />
              <EntityHBar
                series={unitSeries}
                valueIsMoney={false}
                onBarClick={(row) => openDrill({ unit: row.key || row.name })}
              />
            </Card>
            <Card className="p-4 lg:col-span-2">
              <CardHeader eyebrow="Themes" title="Observation concentration by Unique theme" />
              <ParetoBar
                series={themeSeries}
                onBarClick={(row) => openDrill({ theme: row.key || row.name })}
              />
            </Card>
            <Card className="p-4 lg:col-span-2">
              <CardHeader eyebrow="Heatmap" title="Area × risk rating" />
              <RiskHeatmapGrid
                series={heat.series || []}
                bands={heat.bands || ["High", "Medium", "Low"]}
                showTotal
                onCellClick={(area, band) => openDrill({ area, rating: band })}
                onEntityClick={(area) => openDrill({ area })}
              />
            </Card>
          </div>

          <Card className="p-4 space-y-3">
            <CardHeader eyebrow="Attention" title="Cross-entity & recurring themes" />
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                    <th className="text-left py-2">Theme</th>
                    <th className="text-right py-2">Entities</th>
                    <th className="text-right py-2">Obs</th>
                    <th className="text-right py-2">Max rating</th>
                    <th className="text-left py-2 pl-3">Entities</th>
                  </tr>
                </thead>
                <tbody>
                  {(dashboard.cross_entity_themes || []).map((t) => (
                    <tr
                      key={t.theme}
                      className="border-b border-border/60 cursor-pointer hover:bg-secondary/30"
                      onClick={() => openDrill({ theme: t.theme })}
                    >
                      <td className="py-2 font-medium">{t.theme}</td>
                      <td className="text-right py-2">{t.entity_count}</td>
                      <td className="text-right py-2">{t.observation_count}</td>
                      <td className="text-right py-2">{t.max_rating}</td>
                      <td className="py-2 pl-3 text-xs text-muted-foreground">{(t.entities || []).join(", ")}</td>
                    </tr>
                  ))}
                  {!(dashboard.cross_entity_themes || []).length && (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-muted-foreground text-sm">
                        No cross-entity themes in this filter set.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            {(dashboard.recurring_themes || []).length > 0 && (
              <div className="text-xs text-muted-foreground">
                Recurring across periods:{" "}
                {(dashboard.recurring_themes || []).slice(0, 8).map((r) => r.theme).join(" · ")}
              </div>
            )}
          </Card>

          {drill && (
            <Card className="p-4 space-y-3">
              <div className="flex items-center gap-2">
                <ListChecks size={14} />
                <span className="text-sm font-medium">Drill-down · {drill.count} observation(s)</span>
                <SecondaryButton type="button" className="ml-auto" onClick={() => setDrill(null)}>
                  Close
                </SecondaryButton>
              </div>
              <div className="overflow-x-auto max-h-[24rem]">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                      <th className="text-left py-2">Theme</th>
                      <th className="text-left py-2">Entity</th>
                      <th className="text-left py-2">Unit</th>
                      <th className="text-left py-2">Rating</th>
                      <th className="text-left py-2">Title</th>
                      <th className="text-left py-2">AOR</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(drill.items || []).map((it) => {
                      const aorHref =
                        it.source_report_id && it.source_observation_id
                          ? `/operations/edit-audit-report/observation?reportId=${encodeURIComponent(it.source_report_id)}&observationId=${encodeURIComponent(it.source_observation_id)}`
                          : null;
                      return (
                        <tr key={it.id} className="border-b border-border/50 align-top">
                          <td className="py-2 pr-2 text-xs">{it.unique_theme}</td>
                          <td className="py-2 pr-2 text-xs">{it.entity}</td>
                          <td className="py-2 pr-2 text-xs">{it.unit}</td>
                          <td className="py-2 pr-2 text-xs">{it.rating}</td>
                          <td className="py-2 text-xs max-w-md">{it.title}</td>
                          <td className="py-2 text-xs">
                            {aorHref ? (
                              <Link
                                to={aorHref}
                                className="text-ink underline underline-offset-2"
                                onClick={(e) => e.stopPropagation()}
                              >
                                Open
                              </Link>
                            ) : (
                              <span className="text-muted-foreground">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
