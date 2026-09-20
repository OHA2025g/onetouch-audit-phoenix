import React, { useCallback, useEffect, useMemo, useState } from "react";
import { api, apiErrorMessage, fmtNum } from "@/lib/api";
import { Card, CardHeader, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import { BookOpen, ChevronDown, ChevronRight, LayoutDashboard, RefreshCw, Search } from "lucide-react";
import { cn } from "@/lib/utils";

const VIEW_OPEN = "open";
const VIEW_ALL = "all";
const VIEW_PENDING = "pending";
const VIEW_PARTIAL = "partial";
const VIEW_RECEIVED = "received";

function healthLabel(health) {
  switch (health) {
    case "complete":
      return "Complete";
    case "on_track":
      return "On track";
    case "at_risk":
      return "At risk";
    case "critical":
      return "Critical";
    default:
      return health || "—";
  }
}

function formatAsOn(isoDate) {
  if (!isoDate) return "";
  const d = new Date(isoDate);
  if (Number.isNaN(d.getTime())) return isoDate;
  return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "2-digit" }).replace(/ /g, "-");
}

function formatDisplayDate(value) {
  if (!value) return "—";
  // Accept ISO, YYYY-MM-DD, or already-formatted strings
  const d = new Date(value);
  if (!Number.isNaN(d.getTime()) && String(value).match(/\d{4}-\d{2}/)) {
    return d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "2-digit" }).replace(/ /g, "-");
  }
  return value;
}

function StatusBadge({ status, bucket }) {
  const tone =
    bucket === "received"
      ? "border-emerald-300 text-emerald-800 bg-emerald-50"
      : bucket === "partially_received"
        ? "border-amber-300 text-amber-900 bg-amber-50"
        : bucket === "not_applicable"
          ? "border-border text-muted-foreground bg-secondary/40"
          : "border-rose-300 text-rose-800 bg-rose-50";
  return (
    <span className={cn("inline-block text-[10px] mono uppercase px-1.5 py-0.5 border whitespace-nowrap", tone)}>
      {status || "Pending"}
    </span>
  );
}

function SubmissionProgressBar({ pct }) {
  const value = Math.max(0, Math.min(100, Number(pct) || 0));
  const tone = value >= 100 ? "bg-emerald-600" : value >= 60 ? "bg-sky-600" : value >= 25 ? "bg-amber-500" : "bg-rose-600";
  return (
    <div className="w-full min-w-[100px]">
      <div className="flex justify-between text-[10px] mono mb-1">
        <span>{value.toFixed(1)}%</span>
      </div>
      <div className="h-2 bg-secondary border border-border overflow-hidden">
        <div className={cn("h-full transition-all", tone)} style={{ width: `${value}%` }} />
      </div>
    </div>
  );
}

export default function IaScopeSubmissionDashboard({
  packId,
  versions,
  live,
  onOpenPack,
  onOpenScope,
  title,
  eyebrow,
  openPackLabel = "Open pack",
  emptyCtaLabel = "Go to IA Scope Pack",
}) {
  const [loading, setLoading] = useState(false);
  const [dash, setDash] = useState(null);
  const [selectedPackId, setSelectedPackId] = useState(packId || live?.id || "");
  const [localVersions, setLocalVersions] = useState(versions || []);
  const [viewMode, setViewMode] = useState(VIEW_OPEN);
  const [areaFilter, setAreaFilter] = useState("");
  const [scopeFilter, setScopeFilter] = useState("");
  const [query, setQuery] = useState("");
  const [showScopeRollup, setShowScopeRollup] = useState(false);

  useEffect(() => {
    setLocalVersions(versions || []);
  }, [versions]);

  const loadDashboard = useCallback(async (id) => {
    setLoading(true);
    try {
      const qs = id ? `?pack_id=${encodeURIComponent(id)}` : "";
      const requests = [api.get(`/ia-scope/dashboard${qs}`)];
      if (!versions) {
        requests.push(api.get("/ia-scope/versions"));
      }
      const [dashRes, verRes] = await Promise.all(requests);
      setDash(dashRes.data);
      setSelectedPackId(dashRes.data?.pack_id || id || "");
      if (verRes?.data?.versions) {
        setLocalVersions(verRes.data.versions);
      }
    } catch (e) {
      setDash(null);
      toast.error(apiErrorMessage(e, "Failed to load submission dashboard"));
    } finally {
      setLoading(false);
    }
  }, [versions]);

  useEffect(() => {
    loadDashboard(packId || live?.id || "");
  }, [packId, live?.id, loadDashboard]);

  const scopes = dash?.scopes || [];
  const totals = dash?.totals || {};
  const versionOptions = localVersions || [];
  const areas = dash?.areas || [];
  const requirements = dash?.requirements || [];

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return requirements.filter((row) => {
      if (areaFilter && row.area !== areaFilter) return false;
      if (scopeFilter !== "" && String(row.scope_row_index) !== String(scopeFilter)) return false;
      const bucket = row.status_bucket || "pending";
      if (viewMode === VIEW_OPEN && !row.is_open) return false;
      if (viewMode === VIEW_PENDING && bucket !== "pending") return false;
      if (viewMode === VIEW_PARTIAL && bucket !== "partially_received") return false;
      if (viewMode === VIEW_RECEIVED && bucket !== "received") return false;
      if (q) {
        const hay = `${row.sr_no} ${row.area} ${row.particulars} ${row.remarks} ${row.scope} ${row.team_member_name}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [requirements, areaFilter, scopeFilter, viewMode, query]);

  const listTitle = title || dash?.list_title || "Pending Requirement List";
  const listEyebrow = eyebrow || "Data requirement monitoring";
  const asOn = formatAsOn(dash?.as_of_label || dash?.as_of);
  const entityLabel = dash?.entity_label || "IA Scope pack";

  const viewTabs = [
    { id: VIEW_OPEN, label: "Open", count: dash?.open_count ?? (totals.pending || 0) + (totals.partially_received || 0) },
    { id: VIEW_PENDING, label: "Pending", count: totals.pending },
    { id: VIEW_PARTIAL, label: "Partial", count: totals.partially_received },
    { id: VIEW_RECEIVED, label: "Received", count: totals.received },
    { id: VIEW_ALL, label: "All", count: totals.requirement_rows || requirements.length },
  ];

  return (
    <div className="space-y-6" data-testid="ia-scope-submission-dashboard">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="eyebrow mb-1">{listEyebrow}</div>
          <h2 className="text-lg font-medium">{listTitle}{asOn ? ` as on ${asOn}` : ""}</h2>
          <p className="text-xs text-muted-foreground mt-1 max-w-3xl">
            <span className="font-medium text-foreground">{entityLabel}</span>
            {dash?.period_label ? <> · {dash.period_label}</> : null}
            {dash?.version != null ? <> · v{dash.version}</> : null}
            {" · "}Aligned to Sample 4 pending requirement list (Area, Particulars, period, dates, Status, Remarks).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-[10px] mono uppercase text-muted-foreground">
            Pack version
            <select
              value={selectedPackId || ""}
              onChange={(e) => loadDashboard(e.target.value)}
              className="block mt-1 border border-border bg-card px-2 py-1.5 text-xs min-w-[220px]"
            >
              {!versionOptions.length && <option value="">No packs yet</option>}
              {versionOptions.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.fy} {v.period} · v{v.version} · {(v.status || "").toUpperCase()}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            onClick={() => loadDashboard(selectedPackId)}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60 disabled:opacity-40"
          >
            <RefreshCw className={cn("w-3.5 h-3.5", loading && "animate-spin")} /> Refresh
          </button>
          {selectedPackId && onOpenPack && (
            <button
              type="button"
              onClick={() => onOpenPack?.(selectedPackId)}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs mono uppercase bg-primary text-primary-foreground"
            >
              <BookOpen className="w-3.5 h-3.5" /> {openPackLabel}
            </button>
          )}
        </div>
      </div>

      {loading && !dash ? (
        <Loading />
      ) : !dash ? (
        <Card className="p-8 text-center space-y-3">
          <LayoutDashboard className="w-10 h-10 mx-auto text-muted-foreground" />
          <p className="text-sm text-muted-foreground">No live IA Scope pack yet. Commit a workbook from IA Scope Pack to start monitoring.</p>
          {onOpenPack && (
            <button
              type="button"
              onClick={() => onOpenPack?.(null)}
              className="px-4 py-2 text-xs mono uppercase border border-border hover:bg-secondary/60"
            >
              {emptyCtaLabel}
            </button>
          )}
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            <KpiTile
              label="Overall submission"
              value={`${dash.overall_submission_pct ?? 0}%`}
              tone={dash.overall_submission_pct >= 60 ? "good" : "warn"}
              sub={`${dash.fy || ""} ${dash.period || ""}`}
            />
            <KpiTile label="Open items" value={fmtNum(dash.open_count)} tone={dash.open_count ? "crit" : "good"} sub="Pending + Partial" />
            <KpiTile label="Pending" value={fmtNum(totals.pending)} tone={totals.pending ? "crit" : "good"} />
            <KpiTile label="Partially received" value={fmtNum(totals.partially_received)} tone="warn" />
            <KpiTile label="Received" value={fmtNum(totals.received)} tone="good" sub={`of ${fmtNum(totals.applicable)} applicable`} />
            <KpiTile label="Audit scopes" value={fmtNum(totals.scopes)} tone="info" sub={`${fmtNum(totals.with_documents)} with docs`} />
          </div>

          <Card>
            <button
              type="button"
              onClick={() => setShowScopeRollup((v) => !v)}
              className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-secondary/30"
            >
              <div>
                <div className="text-[10px] mono uppercase text-muted-foreground">By Audit Scope</div>
                <div className="text-sm font-medium">Submission rollup</div>
              </div>
              {showScopeRollup ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </button>
            {showScopeRollup && (
              <div className="overflow-x-auto border-t border-border">
                <table className="tbl w-full text-sm">
                  <thead>
                    <tr>
                      <th className="text-left w-12">Sr</th>
                      <th className="text-left">Scope</th>
                      <th className="text-left">Team Lead</th>
                      <th className="text-left min-w-[140px]">Submission %</th>
                      <th>Pending</th>
                      <th>Partial</th>
                      <th>Received</th>
                      <th>Health</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {scopes.map((row) => (
                      <tr key={row.scope_row_index}>
                        <td className="mono text-xs">{row.sr_no ?? row.scope_row_index + 1}</td>
                        <td className="text-left">
                          <div className="font-medium text-sm">{row.scope || "—"}</div>
                          <div className="text-[10px] text-muted-foreground mono">
                            {row.functional_area || "—"} · {row.applicable}/{row.total} applicable
                          </div>
                        </td>
                        <td className="text-left text-xs">{row.team_lead_name || <span className="text-muted-foreground">Unassigned</span>}</td>
                        <td><SubmissionProgressBar pct={row.submission_pct} /></td>
                        <td className={row.pending ? "text-crit font-medium" : ""}>{row.pending}</td>
                        <td className="text-amber-700">{row.partially_received}</td>
                        <td className="text-good font-medium">{row.received}</td>
                        <td>
                          <span className={cn(
                            "text-[10px] mono uppercase px-1.5 py-0.5 border",
                            row.health === "complete" && "border-emerald-300 text-emerald-800 bg-emerald-50",
                            row.health === "on_track" && "border-sky-300 text-sky-800 bg-sky-50",
                            row.health === "at_risk" && "border-amber-300 text-amber-800 bg-amber-50",
                            row.health === "critical" && "border-rose-300 text-rose-800 bg-rose-50",
                          )}>
                            {healthLabel(row.health)}
                          </span>
                        </td>
                        <td>
                          {onOpenScope ? (
                            <button
                              type="button"
                              onClick={() => onOpenScope?.(selectedPackId, row.scope_row_index)}
                              className="text-[10px] mono uppercase text-primary hover:underline"
                            >
                              Open
                            </button>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card>
            <CardHeader
              eyebrow="Sample 4 layout"
              title="Pending Requirement List"
              right={
                <span className="text-[10px] mono text-muted-foreground">
                  Showing {fmtNum(filteredRows.length)} of {fmtNum(requirements.length)}
                </span>
              }
            />

            <div className="px-4 pb-3 flex flex-wrap gap-2 items-center border-b border-border">
              <div className="flex flex-wrap gap-1">
                {viewTabs.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setViewMode(tab.id)}
                    className={cn(
                      "px-2.5 py-1 text-[10px] mono uppercase border",
                      viewMode === tab.id ? "bg-primary text-primary-foreground border-primary" : "border-border hover:bg-secondary/50",
                    )}
                  >
                    {tab.label} ({fmtNum(tab.count)})
                  </button>
                ))}
              </div>
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Area
                <select
                  value={areaFilter}
                  onChange={(e) => setAreaFilter(e.target.value)}
                  className="block mt-1 border border-border bg-card px-2 py-1.5 text-xs min-w-[180px]"
                >
                  <option value="">All areas</option>
                  {areas.map((a) => (
                    <option key={a} value={a}>{a}</option>
                  ))}
                </select>
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Audit scope
                <select
                  value={scopeFilter}
                  onChange={(e) => setScopeFilter(e.target.value)}
                  className="block mt-1 border border-border bg-card px-2 py-1.5 text-xs min-w-[180px]"
                >
                  <option value="">All scopes</option>
                  {scopes.map((s) => (
                    <option key={s.scope_row_index} value={String(s.scope_row_index)}>
                      {s.scope || `Scope ${s.scope_row_index + 1}`}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground flex-1 min-w-[200px]">
                Search
                <div className="relative mt-1">
                  <Search className="w-3.5 h-3.5 absolute left-2 top-1/2 -translate-y-1/2 text-muted-foreground" />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Particulars, remarks, assignee…"
                    className="w-full border border-border bg-card pl-7 pr-2 py-1.5 text-xs"
                  />
                </div>
              </label>
            </div>

            <div className="overflow-x-auto">
              <table className="tbl w-full text-sm" data-testid="pending-requirement-list-table">
                <thead>
                  <tr>
                    <th className="w-12">Sr. No</th>
                    <th className="text-left min-w-[140px]">Area</th>
                    <th className="text-left min-w-[280px]">Particulars</th>
                    <th className="text-left min-w-[120px]">Relevant period</th>
                    <th>Annexure</th>
                    <th>Date of Request</th>
                    <th>Date of Receipt</th>
                    <th>Status</th>
                    <th className="text-left min-w-[140px]">Remarks</th>
                    <th className="text-left">Audit Scope</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRows.map((row) => (
                    <tr key={row.id} className={row.is_open ? "" : "opacity-80"}>
                      <td className="mono text-xs">{row.sr_no}</td>
                      <td className="text-left text-xs font-medium">{row.area || "—"}</td>
                      <td className="text-left text-xs leading-snug max-w-md">{row.particulars || "—"}</td>
                      <td className="text-left text-xs whitespace-nowrap">{row.relevant_period || "—"}</td>
                      <td className="text-xs">{row.annexure || "—"}</td>
                      <td className="text-xs whitespace-nowrap">{formatDisplayDate(row.date_of_request)}</td>
                      <td className="text-xs whitespace-nowrap">{formatDisplayDate(row.date_of_receipt)}</td>
                      <td><StatusBadge status={row.status} bucket={row.status_bucket} /></td>
                      <td className="text-left text-xs text-muted-foreground max-w-[180px]">{row.remarks || "—"}</td>
                      <td className="text-left text-xs">
                        <div>{row.scope || "—"}</div>
                        {row.team_member_name ? (
                          <div className="text-[10px] text-muted-foreground">{row.team_member_name}</div>
                        ) : null}
                      </td>
                      <td>
                        {onOpenScope ? (
                          <button
                            type="button"
                            onClick={() => onOpenScope?.(selectedPackId, row.scope_row_index)}
                            className="text-[10px] mono uppercase text-primary hover:underline"
                          >
                            Open
                          </button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                  {!filteredRows.length && (
                    <tr>
                      <td colSpan={11} className="text-center text-muted-foreground py-10 text-sm">
                        No requirements match the current filters
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
