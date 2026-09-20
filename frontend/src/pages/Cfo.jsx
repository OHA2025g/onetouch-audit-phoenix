import React, { useEffect, useMemo, useState } from "react";
import { api, fmtINR, downloadExport } from "@/lib/api";
import { entityName, ENTITY_NAMES } from "@/lib/entities";
import { KpiTile, SectionHeader, Card, CardHeader, Eyebrow, RiskBadge, PrimaryButton, SecondaryButton, PageHeader, EmptyState } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, ResponsiveContainer, Tooltip, CartesianGrid, Cell } from "recharts";
import { Download, FileText, Play, ShieldAlert, Sparkles } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { RiskHeatmapGrid, heatmapDrillPath } from "@/components/charts";
import { readCfoInsightsCache, writeCfoInsightsCache } from "@/lib/cfoInsightsCache";

const FILTER_KEYS = ["entity", "period", "department", "cost_center", "consider"];

const FALLBACK_OPTIONS = {
  entities: Object.entries(ENTITY_NAMES).map(([code, name]) => ({ code, name })),
  periods: ["2026-02", "2026-01", "2025-12"],
  departments: ["Finance", "Collections", "Legal", "Leasing", "Internal Audit"],
  cost_centers: [
    { code: "west", name: "West region" },
    { code: "south", name: "South region" },
    { code: "north", name: "North region" },
    { code: "central", name: "Central region" },
  ],
  consider_options: [
    { code: "all", name: "All (gross + managed)" },
    { code: "consider", name: "Consider" },
    { code: "not_consider", name: "No consider" },
  ],
};

const KPI_INFO = {
  total_debtor_ageing: {
    source: "Partywise.xlsx Total (= Main.xlsx Total) - all party rows",
    fields: "Total (gross outstanding per party)",
    formula: "SUM(total) across ALL party rows (including Not consider)",
    meaning: "Gross debtor balance before SD, prepayment, or provision - matches Main.xlsx",
  },
  net_exposure: {
    source: "Partywise.xlsx / PPT.xlsx - Consider rows only",
    fields: "Net O/S (typically Total − Prepayment − Security Deposit)",
    formula: "SUM(net_os) where Consider/No consider = Consider",
    meaning: "Managed net exposure. Excludes Excel Not-consider rows (e.g. Net Os NIL)",
  },
  provision: {
    source: "Partywise.xlsx / PPT.xlsx - Consider rows only",
    fields: "Provision",
    formula: "SUM(provision) where Consider/No consider = Consider",
    meaning: "Provision on the managed portfolio (same population as PPT)",
  },
  net_after_provision: {
    source: "Partywise.xlsx / PPT.xlsx - Consider rows only",
    fields: "Net off Provision (typically Net O/S − Provision)",
    formula: "SUM(net_after_provision) where Consider/No consider = Consider",
    meaning: "Residual managed exposure after provisioning",
  },
  exposure_360: {
    source: "Partywise.xlsx ageing buckets - all party rows",
    fields: "361 to 730 + Above 730  |  subtitle uses Above 730 only",
    formula: "Main: SUM(b_361_730)+SUM(b_above_730) across ALL parties · Subtitle: SUM(b_above_730)",
    meaning: "Gross amount aged beyond 360 days across the full register",
  },
  high_risk_cases: {
    source: "Derived risk scoring on Consider rows",
    fields: "net_after_provision, ageing buckets, ia_remark, reason, provision, security_deposit",
    formula: "Count Consider parties where risk_band ∈ {Very High, Critical} (score > 70)",
    meaning: "Managed parties with elevated audit risk based on exposure, ageing, and evidence gaps",
  },
  open_exceptions: {
    source: "System-generated from party data after Excel load (not an Excel column)",
    fields: "Ageing buckets, reason, ia_remark, provision, net_after_provision",
    formula: "Count exceptions where status = Open (up to 2 control failures per party)",
    meaning: "Open control failures such as aged exposure, missing reason/IA remark, litigation/F&F gaps",
  },
  open_tasks: {
    source: "System-generated from Critical/High exceptions",
    fields: "Exception severity + status",
    formula: "Count tasks where status ≠ Closed",
    meaning: "Active remediation tasks created only for Critical or High exceptions",
  },
  sla_breached: {
    source: "Derived from task SLA timelines (P1 = 5 days, P2 = 10 days)",
    fields: "sla_consumed_pct, status",
    formula: "Count open tasks where sla_consumed_pct ≥ 100%",
    meaning: "Remediation tasks that have exceeded their SLA due date",
  },
  pre_breach_alerts: {
    source: "Derived from task SLA consumption",
    fields: "sla_consumed_pct, status",
    formula: "Count open tasks where 75% ≤ sla_consumed_pct < 100%",
    meaning: "Tasks approaching SLA breach - early warning for owners",
  },
  evidence_pending: {
    source: "Task evidence checklist (system)",
    fields: "evidence_uploaded, status",
    formula: "Count open tasks with empty evidence_uploaded",
    meaning: "Open tasks still waiting for supporting evidence upload",
  },
  cfo_escalations: {
    source: "Escalation ladder from task SLA % consumed",
    fields: "escalation_level (L3/L4/L5), status",
    formula: "Count open tasks with escalation_level ∈ {L3, L4, L5} (L3 starts at ≥100% SLA)",
    meaning: "Cases escalated to CFO attention due to breached or severely overdue SLAs",
  },
};

export default function CfoCockpit() {
  const [data, setData] = useState(null);
  const [insights, setInsights] = useState(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [insightsOpen, setInsightsOpen] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [forecastSnap, setForecastSnap] = useState(null);
  const nav = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const filters = useMemo(() => ({
    entity: searchParams.get("entity") || "",
    period: searchParams.get("period") || "2026-02",
    department: searchParams.get("department") || "",
    cost_center: searchParams.get("cost_center") || "",
    consider: searchParams.get("consider") || "",
  }), [searchParams]);

  const filterQuery = useMemo(() => {
    const params = {};
    FILTER_KEYS.forEach((key) => {
      const val = filters[key];
      if (!val) return;
      if (key === "period" && val === "2026-02") return;
      if (key === "consider" && val === "all") return;
      params[key] = val;
    });
    return params;
  }, [filters]);

  const filterQueryKey = useMemo(() => JSON.stringify(filterQuery), [filterQuery]);

  // Restore session-cached insights when returning to CFO (or matching filters).
  useEffect(() => {
    const cached = readCfoInsightsCache(filterQueryKey);
    if (cached?.insights) {
      setInsights(cached.insights);
      setInsightsOpen(cached.open || "cfo-insights");
    } else {
      setInsights(null);
      setInsightsOpen("");
    }
  }, [filterQueryKey]);

  const kpiPath = (key) => {
    const qs = new URLSearchParams();
    if (filters.entity) qs.set("entity", filters.entity);
    if (filters.consider && filters.consider !== "all") qs.set("consider", filters.consider);
    const s = qs.toString();
    return s ? `/kpi/${key}?${s}` : `/kpi/${key}`;
  };

  const setFilter = (key, value) => {
    const next = new URLSearchParams(searchParams);
    next.delete("process"); // drop legacy process URL param
    const clearableDefaults = {
      period: "2026-02",
      consider: "all",
      entity: "",
      department: "",
      cost_center: "",
    };
    if (!value || value === clearableDefaults[key]) next.delete(key);
    else next.set(key, value);
    setSearchParams(next, { replace: true });
  };

  const clearFilters = () => setSearchParams({}, { replace: true });

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    setData(null);
    api.get("/dashboard/cfo", { params: JSON.parse(filterQueryKey) })
      .then((r) => { if (!cancelled) setData(r.data); })
      .catch(() => {
        if (!cancelled) {
          setError("Failed to load CFO dashboard - sign in again if session expired");
          toast.error("Failed to load CFO dashboard");
        }
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [filterQueryKey]);

  useEffect(() => {
    api.get("/forecasts/latest")
      .then((r) => setForecastSnap(r.data.forecast || null))
      .catch(() => setForecastSnap(null));
  }, []);

  const persistInsightsOpen = (value) => {
    setInsightsOpen(value);
    if (insights) writeCfoInsightsCache(filterQueryKey, insights, value || "cfo-insights");
  };

  const [controlsBusy, setControlsBusy] = useState(false);

  const genNarrative = async () => {
    setAiLoading(true);
    try {
      // Fast path: skip LLM — insights are grounded in live portfolio data.
      const { data: nd } = await api.post("/ai/narrative", {
        context: "CFO Command Center",
        metrics: data?.kpis || {},
        use_llm: false,
      });
      const next = nd.insights || null;
      setInsights(next);
      if (next) {
        setInsightsOpen("cfo-insights");
        writeCfoInsightsCache(filterQueryKey, next, "cfo-insights");
      }
    } catch { toast.error("AI generation failed"); }
    setAiLoading(false);
  };

  const runControls = async () => {
    if (controlsBusy) return;
    setControlsBusy(true);
    try {
      const { data: r } = await api.post("/controls/run");
      const s = r.summary || {};
      const executed = s.executed ?? 0;
      const failedRows = r.total_failed ?? s.total_failed ?? 0;
      const controlsWithFails = (r.runs || []).filter((x) => (x.failed || 0) > 0).length;
      if (failedRows > 0) {
        toast.warning(
          `Controls completed · ${executed} executed · ${controlsWithFails} controls flagged · ${Number(failedRows).toLocaleString("en-IN")} exception rows`,
          { duration: 6000 },
        );
      } else {
        toast.success(`Controls completed · ${executed} executed · no exceptions`);
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || e?.message || "Control run failed");
    } finally {
      setControlsBusy(false);
    }
  };

  const exportXlsx = async () => {
    try {
      await downloadExport("/exports/cfo.xlsx", "onetouch-cfo.xlsx", filterQuery);
      toast.success("XLSX downloaded");
    } catch {
      toast.error("XLSX export failed");
    }
  };

  const exportPdf = async () => {
    try {
      await downloadExport("/exports/cfo.pdf", "onetouch-cfo.pdf", filterQuery);
      toast.success("PDF downloaded");
    } catch (e) {
      toast.error(e?.message || e?.response?.data?.detail || "PDF export failed");
    }
  };

  if (error && !data) {
    return (
      <LoadError
        message={error}
        onRetry={() => {
          setError("");
          setLoading(true);
          api.get("/dashboard/cfo", { params: JSON.parse(filterQueryKey) })
            .then((r) => setData(r.data))
            .catch(() => setError("Failed to load CFO dashboard - sign in again if session expired"))
            .finally(() => setLoading(false));
        }}
      />
    );
  }
  if (!data) return <Loading />;
  const k = data.kpis;
  const opts = data.filters?.options || FALLBACK_OPTIONS;
  const activeFilterCount = FILTER_KEYS.filter((key) => {
    const v = filters[key];
    if (!v) return false;
    if (key === "period" && v === "2026-02") return false;
    if (key === "consider" && (v === "all" || !v)) return false;
    return true;
  }).length;
  const considerLabel = (opts.consider_options || FALLBACK_OPTIONS.consider_options)
    .find((o) => o.code === filters.consider)?.name;
  const scopeLabel = [
    filters.entity ? entityName(filters.entity) : "all entities",
    filters.cost_center ? `${filters.cost_center} region` : null,
    filters.department || null,
    filters.consider && filters.consider !== "all" ? (considerLabel || filters.consider) : null,
    filters.period || "2026-02",
  ].filter(Boolean).join(" · ");

  return (
    <div data-testid="cfo-cockpit" className="space-y-8 fade-up">
      <PageHeader
        eyebrow="CFO · Command Center"
        title="Audit Readiness"
        subtitle={`Enterprise view · ${new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })} · ${scopeLabel}${loading ? " · refreshing…" : ""}`}
        right={
          <>
            <SecondaryButton as={Link} to="/audit-committee" data-testid="cta-audit-committee">Audit Committee</SecondaryButton>
            <SecondaryButton as={Link} to="/risk-heatmap" data-testid="cta-risk-intel">Risk Intelligence</SecondaryButton>
            <SecondaryButton onClick={runControls} disabled={controlsBusy} data-testid="cta-run-controls">
              <Play size={11}/> {controlsBusy ? "Running Controls…" : "Run All Controls"}
            </SecondaryButton>
            <PrimaryButton onClick={exportXlsx} data-testid="cta-export-xlsx"><Download size={11}/> XLSX</PrimaryButton>
            <PrimaryButton onClick={exportPdf} data-testid="cta-export-pdf"><Download size={11}/> Export PDF</PrimaryButton>
          </>
        }
      />

      {/* Reporting Context filters */}
      <Card className="px-5 py-4" data-testid="cfo-reporting-context">
        <div className="flex items-center justify-between mb-3">
          <Eyebrow>Reporting Context · URL-Synced{activeFilterCount ? ` · ${activeFilterCount} active` : ""}</Eyebrow>
          <button
            type="button"
            onClick={clearFilters}
            disabled={!activeFilterCount && filters.period === "2026-02"}
            className="mono text-[10px] uppercase text-muted-foreground hover:text-ink disabled:opacity-40"
            data-testid="cfo-filter-clear"
          >
            Clear
          </button>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          <FilterSelect
            label="Entity"
            testid="cfo-filter-entity"
            value={filters.entity}
            onChange={(v) => setFilter("entity", v)}
            options={[
              { value: "", label: "All entities" },
              ...(opts.entities || []).map((e) => ({ value: e.code, label: e.name || e.code })),
            ]}
          />
          <FilterSelect
            label="Period"
            testid="cfo-filter-period"
            value={filters.period}
            onChange={(v) => setFilter("period", v)}
            options={(opts.periods || FALLBACK_OPTIONS.periods).map((p) => ({
              value: p,
              label: p === "2026-02" ? `${p} (live)` : `${p} (no snapshot)`,
            }))}
          />
          <FilterSelect
            label="Department"
            testid="cfo-filter-department"
            value={filters.department}
            onChange={(v) => setFilter("department", v)}
            options={[
              { value: "", label: "All departments" },
              ...(opts.departments || FALLBACK_OPTIONS.departments).map((d) => ({ value: d, label: d })),
            ]}
          />
          <FilterSelect
            label="Cost Center"
            testid="cfo-filter-cost-center"
            value={filters.cost_center}
            onChange={(v) => setFilter("cost_center", v)}
            options={[
              { value: "", label: "All cost centers" },
              ...(opts.cost_centers || FALLBACK_OPTIONS.cost_centers).map((c) => ({ value: c.code, label: c.name })),
            ]}
          />
          <FilterSelect
            label="Consider / No consider"
            testid="cfo-filter-consider"
            value={filters.consider || "all"}
            onChange={(v) => setFilter("consider", v === "all" ? "" : v)}
            options={(opts.consider_options || FALLBACK_OPTIONS.consider_options).map((p) => ({
              value: p.code,
              label: p.name,
            }))}
          />
        </div>
        {data.filters?.snapshot_missing && (
          <div className="mt-3 mono text-[11px] text-warn uppercase tracking-wide" data-testid="cfo-filter-snapshot-missing">
            No ledger snapshot for {filters.period}. Showing empty frame - live period is {data.filters.live_period}.
          </div>
        )}
        {!!filters.department && (
          <div className="mt-2 mono text-[10px] text-muted-foreground uppercase tracking-wide">
            Department filters workflow KPIs / tasks / exceptions. Money tiles still follow entity & region.
          </div>
        )}
        {filters.consider === "not_consider" && (
          <div className="mt-2 mono text-[10px] text-muted-foreground uppercase tracking-wide">
            Showing Partywise rows where Consider/No consider ≠ Consider (e.g. Net Os NIL exclusions).
          </div>
        )}
        {filters.consider === "consider" && (
          <div className="mt-2 mono text-[10px] text-muted-foreground uppercase tracking-wide">
            Showing Partywise managed portfolio (Consider/No consider = Consider).
          </div>
        )}
      </Card>

      {/* KPI tiles row 1 */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <Eyebrow>KPI tiles</Eyebrow>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <KpiTile testid="kpi-total-ageing" tone="ink" label="Total Debtor Ageing" value={fmtINR(k.total_debtor_ageing)} sub="Gross · all parties" info={KPI_INFO.total_debtor_ageing} to={kpiPath("total_debtor_ageing")}/>
          <KpiTile testid="kpi-net-exposure" tone="info" label="Net Exposure" value={fmtINR(k.net_exposure)} sub="Consider · after SD/prepay" info={KPI_INFO.net_exposure} to={kpiPath("net_exposure")}/>
          <KpiTile testid="kpi-provision" tone="warn" label="Provision" value={fmtINR(k.provision)} sub="Consider portfolio" info={KPI_INFO.provision} to={kpiPath("provision")}/>
          <KpiTile testid="kpi-net-after-prov" tone="good" label="Net After Provision" value={fmtINR(k.net_after_provision)} sub="Consider portfolio" info={KPI_INFO.net_after_provision} to={kpiPath("net_after_provision")}/>
          <KpiTile testid="kpi-exp-360" tone="crit" label="Exposure > 360d" value={fmtINR(k.exposure_360)} sub={`${fmtINR(k.exposure_730)} > 730d`} info={KPI_INFO.exposure_360} to={kpiPath("exposure_360")}/>
          <KpiTile testid="kpi-high-risk" tone="crit" label="High-Risk Cases" value={k.high_risk_cases} sub="Consider · VH + Critical" info={KPI_INFO.high_risk_cases} to={kpiPath("high_risk_cases")}/>
        </div>
      </div>

      {/* KPI tiles row 2 - workflow */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <KpiTile testid="kpi-open-exc" tone="warn" label="Open Exceptions" value={k.open_exceptions} info={KPI_INFO.open_exceptions} to={kpiPath("open_exceptions")}/>
        <KpiTile testid="kpi-open-tasks" tone="info" label="Open Tasks" value={k.open_tasks} info={KPI_INFO.open_tasks} to={kpiPath("open_tasks")}/>
        <KpiTile testid="kpi-sla-breached" tone="crit" label="SLA Breached" value={k.sla_breached} info={KPI_INFO.sla_breached} to={kpiPath("sla_breached")}/>
        <KpiTile testid="kpi-pre-breach" tone="warn" label="Pre-Breach Alerts" value={k.pre_breach_alerts} info={KPI_INFO.pre_breach_alerts} to={kpiPath("pre_breach_alerts")}/>
        <KpiTile testid="kpi-evidence-pending" tone="info" label="Evidence Pending" value={k.evidence_pending} info={KPI_INFO.evidence_pending} to={kpiPath("evidence_pending")}/>
        <KpiTile testid="kpi-cfo-esc" tone="crit" label="CFO Escalations" value={k.cfo_escalations} info={KPI_INFO.cfo_escalations} to={kpiPath("cfo_escalations")}/>
      </div>

      <Card className="p-4" data-testid="cfo-forecast-strip">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div>
            <div className="eyebrow">Phase 4 · Cash recovery</div>
            <div className="font-medium text-sm">Forecast scenarios (rules v1)</div>
          </div>
          <Link to="/forecast" className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary">
            Open forecast →
          </Link>
        </div>
        {forecastSnap?.scenarios ? (
          <div className="grid grid-cols-3 gap-3">
            {forecastSnap.scenarios.map((s) => (
              <KpiTile
                key={s.name}
                tone={s.name === "downside" ? "crit" : s.name === "best" ? "info" : "warn"}
                label={s.name}
                value={fmtINR(s.expected_cash)}
                sub={`×${s.scalar}`}
              />
            ))}
          </div>
        ) : (
          <EmptyState
            title="No forecast yet"
            hint="Run cash scenarios on the Forecast page to populate this band."
            to="/forecast"
            actionLabel="Open Forecast →"
            className="py-6"
          />
        )}
      </Card>

      {/* AI Insights + Action queue - collapsible */}
      <Card className="overflow-hidden" data-testid="cfo-ai-insights-card">
        <Accordion type="single" collapsible value={insightsOpen} onValueChange={persistInsightsOpen}>
          <AccordionItem value="cfo-insights" className="border-0">
            <div className="px-5 py-3 border-b border-border flex items-center justify-between gap-4">
              <AccordionTrigger className="flex-1 py-0 hover:no-underline [&>svg]:text-muted-foreground">
                <div className="text-left">
                  <div className="eyebrow mb-0.5">Assurance AI</div>
                  <div className="font-medium tracking-tight">CFO AI Insights</div>
                  {!insightsOpen && insights?.headline && (
                    <p className="text-xs text-muted-foreground mt-1 line-clamp-1 font-normal normal-case tracking-normal">{insights.headline}</p>
                  )}
                </div>
              </AccordionTrigger>
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); genNarrative(); }}
                disabled={aiLoading}
                className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary disabled:opacity-50 flex items-center gap-1 shrink-0"
                data-testid="ai-narrative-refresh"
              >
                <Sparkles size={11}/> {aiLoading ? "Generating…" : (insights ? "Refresh" : "Generate")}
              </button>
            </div>
            <AccordionContent className="pb-0">
              <div className="p-5 grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2">
                  {insights ? (
                    <CfoInsightsPanel insights={insights}/>
                  ) : (
                    <>
                      <div className="mono text-[10px] uppercase text-muted-foreground mb-2">PRESS GENERATE FOR INSTANT BRIEFING</div>
                      <p className="text-[15px] leading-relaxed text-foreground">
                        Generate a structured executive briefing with exposure snapshot, concentration analysis, and control gaps — grounded in live portfolio data. Insights stay available for this browser session when you navigate away and return.
                      </p>
                    </>
                  )}
                </div>
                <div className="border-l border-border pl-6">
                  <div className="eyebrow mb-3">Action Queue</div>
                  {insights?.priority_actions?.length ? (
                    <PriorityActionsList actions={insights.priority_actions}/>
                  ) : (
                    <div className="space-y-2.5 text-sm">
                      <ActionItem to="/escalation" count={k.cfo_escalations} label="CFO escalations pending"/>
                      <ActionItem to="/tasks/overdue" count={k.sla_breached} label="SLA breached tasks"/>
                      <ActionItem to="/exceptions" count={k.open_exceptions} label="Open exceptions to triage"/>
                      <ActionItem to="/evidence" count={k.evidence_pending} label="Evidence pending upload"/>
                    </div>
                  )}
                </div>
              </div>
            </AccordionContent>
          </AccordionItem>
        </Accordion>
      </Card>

      {/* Process × Entity Heatmap + Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2">
          <CardHeader
            eyebrow="Readiness"
            title="Entity × Risk Band Heatmap"
            right={<span className="mono text-[10px] uppercase text-muted-foreground">Lower = Better · Click to drill</span>}
          />
          <div className="p-5">
            <RiskHeatmapGrid
              series={(data.heatmap || []).map((r) => ({ ...r, key: r.entity }))}
              compact
              onCellClick={(entity, band) => nav(heatmapDrillPath({ entity, band }))}
              onEntityClick={(entity) => nav(heatmapDrillPath({ entity }))}
              onBandClick={(band) => nav(heatmapDrillPath({ band }))}
            />
          </div>
        </Card>

        <Card>
          <CardHeader eyebrow="Ageing Buckets" title="Bucket Waterfall"/>
          <div className="p-3">
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={data.ageing_waterfall} margin={{ top: 10, right: 10, bottom: 30, left: 0 }}>
                <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))"/>
                <XAxis dataKey="bucket" tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))", fontFamily: "JetBrains Mono" }} angle={-30} dy={10}/>
                <YAxis tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }} tickFormatter={v => `${(v/1e7).toFixed(0)}Cr`}/>
                <Tooltip formatter={(v) => fmtINR(v)} contentStyle={{ fontSize: 11, fontFamily: "JetBrains Mono" }}/>
                <Bar dataKey="amount">
                  {data.ageing_waterfall.map((d, i) => (
                    <Cell key={i} fill={i < 3 ? "hsl(var(--chart-1))" : i < 5 ? "hsl(var(--warn))" : "hsl(var(--crit))"}/>
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Trends */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <TrendCard title="SLA Breach Trend · 8-Week" data={data.sla_trend} dataKey="breached" stroke="hsl(var(--warn))"/>
        <TrendCard title="Top Failing Controls" data={(data.dept_overdue.length ? data.dept_overdue.map(d => ({ week: d.department, breached: d.count })) : [])} dataKey="breached" stroke="hsl(var(--crit))" type="bar"/>
        <TrendCard title="Entity Net Exposure" data={data.entity_exposure.slice(0, 8).map(e => ({ week: entityName(e), breached: e.net_after }))} dataKey="breached" stroke="hsl(var(--crit))" type="bar"/>
      </div>

      {/* Top 20 parties by net exposure */}
      <Card>
        <CardHeader eyebrow="Top Unresolved Risks" title="Top 20 Parties by Net Exposure" right={
          <Link to="/parties" className="mono text-[10px] uppercase text-primary hover:underline" data-testid="cfo-view-all-parties">View all →</Link>
        }/>
        <div className="overflow-x-auto">
          <table className="tbl">
            <thead><tr><th>Party</th><th>Entity</th><th>Risk</th><th>Net O/s</th><th>Provision</th><th>Net After Prov.</th><th>IA Remark</th></tr></thead>
            <tbody>
              {data.top20.map(p => (
                <tr key={p.id}>
                  <td><Link to={`/parties/${p.id}`} className="hover:text-primary font-medium" data-testid={`cfo-top-party-${p.id}`}>{p.party}</Link></td>
                  <td className="text-sm text-foreground/80 text-left">{entityName(p)}</td>
                  <td><RiskBadge band={p.risk_band}/></td>
                  <td className="tabular-nums">{fmtINR(p.net_os)}</td>
                  <td className="tabular-nums text-muted-foreground">{fmtINR(p.provision)}</td>
                  <td className="tabular-nums font-medium">{fmtINR(p.net_after_provision)}</td>
                  <td className="text-xs text-muted-foreground">{p.ia_remark || <span className="text-crit mono text-[10px] uppercase">missing</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

const ActionItem = ({ to, count, label }) => (
  <Link to={to} className="flex items-center justify-between hover:bg-secondary/60 px-2 py-1.5 -mx-2">
    <span className="text-foreground/80">{label}</span>
    <span className="mono text-xs px-2 py-0.5 bg-red-50 text-red-700 tabular-nums">{count}</span>
  </Link>
);

const InsightDropdown = ({ id, title, count, children }) => (
  <AccordionItem value={id} className="border border-border bg-card px-4">
    <AccordionTrigger className="py-3 hover:no-underline [&>svg]:text-muted-foreground">
      <span className="flex items-center gap-2">
        <span className="mono text-[11px] uppercase tracking-wider text-foreground">{title}</span>
        {count != null && (
          <span className="mono text-[10px] px-1.5 py-0.5 bg-secondary text-muted-foreground tabular-nums">{count}</span>
        )}
      </span>
    </AccordionTrigger>
    <AccordionContent className="pb-4">{children}</AccordionContent>
  </AccordionItem>
);

const CfoInsightsPanel = ({ insights }) => {
  const exp = insights.exposure || {};
  const wf = insights.workflow_status || {};
  const keyFindings = (insights.key_findings || []).map((f) =>
    typeof f === "string"
      ? { id: "custom", detail: f, title: "Finding", href: "/exceptions?status=Open", explanation: f }
      : f
  );
  const concentration = (insights.concentration || []).slice(0, 4);
  const controlGaps = (insights.control_gaps || []).slice(0, 4);

  const findingHref = (f) => f.href || (f.id ? `/cfo/insights/key_findings/${f.id}` : "/exceptions?status=Open");
  const gapHref = (g) =>
    g.href ||
    (g.control_id
      ? `/cfo/insights/control_gaps/${g.control_id}`
      : `/cfo/insights/control_gaps/${encodeURIComponent(g.gap || "")}`);
  const entityHref = (row) =>
    row.href ||
    (row.entity_code
      ? `/cfo/insights/concentration/${row.entity_code}`
      : `/parties?entity=${row.entity_code || ""}`);

  return (
    <div className="space-y-5" data-testid="cfo-ai-insights">
      <div className="flex items-start justify-between gap-4">
        <p className="text-[16px] leading-snug font-medium text-ink">{insights.headline}</p>
        <div className="mono text-[10px] uppercase text-muted-foreground shrink-0">{insights.generated_at || "Today"}</div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
        {[
          { label: "Net After Prov.", value: exp.net_after_provision, to: "/kpi/net_after_provision" },
          { label: "> 360 Days", value: exp.exposure_360_plus, to: "/kpi/exposure_360" },
          { label: "High-Risk Cases", value: exp.high_risk_cases, to: "/kpi/high_risk_cases" },
          { label: "Open Exceptions", value: wf.open_exceptions, to: "/exceptions?status=Open" },
        ].map((item) => (
          <Link
            key={item.label}
            to={item.to}
            className="border border-border px-3 py-2 bg-secondary/50 hover:border-primary/40 transition-colors"
          >
            <div className="mono text-[9px] uppercase text-muted-foreground mb-0.5">{item.label}</div>
            <div className="text-sm font-medium tabular-nums text-ink">{item.value ?? "-"}</div>
          </Link>
        ))}
      </div>

      {insights.cfo_attention && (
        <div className="border-l-4 border-red-600 bg-red-50/60 px-4 py-3">
          <div className="mono text-[10px] uppercase text-red-700 mb-1">CFO Attention Required</div>
          <p className="text-sm text-red-900 leading-relaxed">{insights.cfo_attention}</p>
        </div>
      )}

      <Accordion type="single" collapsible defaultValue="key-findings" className="space-y-2">
        <InsightDropdown id="key-findings" title="Key Findings" count={keyFindings.length}>
          <div className="space-y-3">
            {keyFindings.map((f, i) => (
              <Link
                key={f.id || i}
                to={findingHref(f)}
                className="block border border-border px-3 py-2.5 hover:border-primary/50 hover:bg-secondary/40 transition-colors"
                data-testid={`cfo-finding-${f.id || i}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="mono text-[10px] uppercase text-muted-foreground mb-0.5">
                      {f.title || "Finding"}
                    </div>
                    <div className="text-sm text-foreground leading-snug">{f.detail || f}</div>
                    {f.explanation && (
                      <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed line-clamp-2">
                        {f.explanation}
                      </p>
                    )}
                  </div>
                  <span className="mono text-[10px] uppercase text-primary shrink-0">Drill →</span>
                </div>
              </Link>
            ))}
          </div>
        </InsightDropdown>

        <InsightDropdown id="control-gaps" title="Control Gaps" count={controlGaps.length}>
          <div className="space-y-3">
            {controlGaps.map((g, i) => (
              <Link
                key={g.control_id || g.gap || i}
                to={gapHref(g)}
                className="block border border-border px-3 py-2.5 hover:border-primary/50 hover:bg-secondary/40 transition-colors"
                data-testid={`cfo-gap-${g.control_id || i}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      {g.control_id && (
                        <span className="mono text-[10px] uppercase text-muted-foreground">{g.control_id}</span>
                      )}
                      {g.severity && (
                        <span className="mono text-[9px] uppercase px-1.5 py-0.5 bg-red-50 text-red-700">
                          {g.severity}
                        </span>
                      )}
                    </div>
                    <div className="text-sm text-foreground leading-snug">{g.gap}</div>
                    {g.explanation && (
                      <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed line-clamp-2">
                        {g.explanation}
                      </p>
                    )}
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="mono text-[10px] uppercase px-1.5 py-0.5 bg-secondary text-foreground/80">
                      {g.count}
                    </div>
                    <div className="mono text-[10px] uppercase text-primary mt-1">Drill →</div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </InsightDropdown>

        <InsightDropdown id="entity-concentration" title="Entity Concentration" count={concentration.length}>
          <div className="space-y-3">
            {concentration.map((row, i) => (
              <Link
                key={row.entity_code || row.entity || i}
                to={entityHref(row)}
                className="block border border-border px-3 py-2.5 hover:border-primary/50 hover:bg-secondary/40 transition-colors"
                data-testid={`cfo-entity-${row.entity_code || i}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-foreground truncate">{entityName(row)}</div>
                    {row.explanation && (
                      <p className="text-xs text-muted-foreground mt-1.5 leading-relaxed line-clamp-2">
                        {row.explanation}
                      </p>
                    )}
                  </div>
                  <div className="shrink-0 text-right">
                    <div className="mono text-[11px] text-muted-foreground">
                      {row.net_after} · {row.share_pct}%
                    </div>
                    <div className="mono text-[10px] uppercase text-primary mt-1">Drill →</div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </InsightDropdown>
      </Accordion>
    </div>
  );
};

const PriorityBadge = ({ priority }) => {
  const tone = priority === "P1" ? "bg-red-50 text-red-700 border-red-200"
    : priority === "P2" ? "bg-amber-50 text-amber-800 border-amber-200"
    : "bg-secondary/60 text-foreground/80 border-border";
  return <span className={`mono text-[10px] uppercase px-1.5 py-0.5 border ${tone}`}>{priority}</span>;
};

/** Fallback buttons when cached insights predate `actions` enrichment. */
function resolveActionButtons(item) {
  if (Array.isArray(item?.actions) && item.actions.length) return item.actions;
  const text = `${item?.action || ""} ${item?.href || ""}`.toLowerCase();
  if (text.includes("escalat")) {
    return [
      { id: "adjudicate", label: "Adjudicate", href: "/escalation", variant: "primary" },
      { id: "overdue", label: "View overdue", href: "/tasks/overdue", variant: "secondary" },
      { id: "agent", label: "Agent pack", href: "/agents?agent=remediation", variant: "secondary" },
    ];
  }
  if (text.includes("sla") || text.includes("breached")) {
    return [
      { id: "clear", label: "Clear breaches", href: "/tasks/overdue", variant: "primary" },
      { id: "sla", label: "SLA tracker", href: "/sla", variant: "secondary" },
      { id: "escalate", label: "Escalate", href: "/escalation", variant: "secondary" },
    ];
  }
  if (text.includes("reason") || text.includes("ia remark") || text.includes("evidence gap")) {
    return [
      { id: "reasons", label: "Review reasons", href: "/reasons", variant: "primary" },
      { id: "exceptions", label: "Open exceptions", href: "/exceptions?status=Open&control_id=AR-EVD-001", variant: "secondary" },
      { id: "parties", label: "Party register", href: "/parties", variant: "secondary" },
    ];
  }
  if (text.includes("control") || text.includes("control_gaps")) {
    return [
      { id: "open", label: "Open cases", href: item.href || "/controls/failed", variant: "primary" },
      { id: "register", label: "Exception register", href: "/exceptions?status=Open", variant: "secondary" },
      { id: "failed", label: "Failed controls", href: "/controls/failed", variant: "secondary" },
    ];
  }
  if (text.includes("evidence") || text.includes("upload")) {
    return [
      { id: "upload", label: "Upload evidence", href: "/evidence", variant: "primary" },
      { id: "requests", label: "Evidence requests", href: "/evidence/requests", variant: "secondary" },
      { id: "tasks", label: "Open tasks", href: "/tasks", variant: "secondary" },
    ];
  }
  if (item?.href) {
    return [{ id: "open", label: "Take action", href: item.href, variant: "primary" }];
  }
  return [];
}

const PriorityActionsList = ({ actions }) => (
  <div className="space-y-2.5" data-testid="cfo-priority-actions">
    {(actions || []).slice(0, 5).map((a, i) => {
      const buttons = resolveActionButtons(a);
      return (
        <div
          key={a.id || i}
          className="text-sm border border-border px-3 py-2.5 bg-card space-y-2.5"
          data-testid={`cfo-action-card-${a.id || i}`}
        >
          <div className="flex items-center gap-2">
            <PriorityBadge priority={a.priority}/>
            <span className="mono text-[10px] uppercase text-muted-foreground">{a.owner}</span>
          </div>
          <div className="text-foreground leading-snug">{a.action}</div>
          <div className="mono text-[10px] text-muted-foreground">{a.metric}</div>
          {buttons.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {buttons.map((btn) => {
                const primary = btn.variant === "primary";
                return (
                  <Link
                    key={btn.id || btn.href}
                    to={btn.href}
                    className={
                      primary
                        ? "mono text-[10px] uppercase px-2.5 py-1.5 bg-primary text-primary-foreground hover:opacity-90"
                        : "mono text-[10px] uppercase px-2.5 py-1.5 border border-border hover:border-primary text-foreground"
                    }
                    data-testid={`cfo-action-btn-${a.id || i}-${btn.id || "go"}`}
                  >
                    {btn.label}
                  </Link>
                );
              })}
            </div>
          )}
        </div>
      );
    })}
  </div>
);

const TrendCard = ({ title, data, dataKey, stroke, type = "line" }) => (
  <Card>
    <CardHeader eyebrow="8-Week Trend" title={title}/>
    <div className="p-3">
      <ResponsiveContainer width="100%" height={180}>
        {type === "bar" ? (
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))"/>
            <XAxis dataKey="week" tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))", fontFamily: "JetBrains Mono" }}/>
            <YAxis tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }} tickFormatter={v => v >= 1e6 ? `${(v/1e7).toFixed(0)}Cr` : v}/>
            <Tooltip formatter={v => v >= 1e6 ? fmtINR(v) : v} contentStyle={{ fontSize: 11 }}/>
            <Bar dataKey={dataKey} fill={stroke}/>
          </BarChart>
        ) : (
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="2 2" stroke="hsl(var(--border))"/>
            <XAxis dataKey="week" tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))", fontFamily: "JetBrains Mono" }}/>
            <YAxis tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}/>
            <Tooltip contentStyle={{ fontSize: 11 }}/>
            <Line type="monotone" dataKey={dataKey} stroke={stroke} strokeWidth={2} dot={{ r: 3 }}/>
          </LineChart>
        )}
      </ResponsiveContainer>
    </div>
  </Card>
);

const FilterSelect = ({ label, value, onChange, options, testid }) => (
  <div>
    <div className="eyebrow mb-1">{label}</div>
    <select
      data-testid={testid}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full border border-border px-2 py-1.5 text-xs mono uppercase tracking-wide bg-card focus:border-primary outline-none"
    >
      {options.map((o) => (
        <option key={`${o.value}-${o.label}`} value={o.value}>{o.label}</option>
      ))}
    </select>
  </div>
);

export { Loading, LoadError } from "@/components/Loading";
