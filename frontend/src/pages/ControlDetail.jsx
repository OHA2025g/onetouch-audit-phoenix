import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import {
  Card, CardHeader, SeverityBadge, StatusPill, EmptyState, KpiTile,
} from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { ArrowLeft } from "lucide-react";

export default function ControlDetail() {
  const { cid } = useParams();
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError("");
    api.get(`/controls/${encodeURIComponent(cid)}`)
      .then((r) => { if (!cancelled) setData(r.data); })
      .catch((e) => {
        if (!cancelled) setError(e?.response?.data?.detail || e?.message || "Failed to load control");
      });
    return () => { cancelled = true; };
  }, [cid]);

  if (error) {
    return (
      <LoadError
        message={error}
        onRetry={() => {
          setError("");
          setData(null);
          api.get(`/controls/${encodeURIComponent(cid)}`)
            .then((r) => setData(r.data))
            .catch((e) => setError(e?.response?.data?.detail || "Failed to load control"));
        }}
      />
    );
  }
  if (!data) return <Loading />;

  const c = data.control || {};
  const s = data.summary || {};
  const latest = data.latest_run;

  return (
    <div data-testid="control-detail" className="space-y-6 fade-up">
      <Link
        to="/controls/library"
        className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink"
        data-testid="control-detail-back"
      >
        <ArrowLeft size={11} /> Control Library
      </Link>

      <div className="border-b border-border pb-5">
        <div className="mono text-[11px] uppercase text-muted-foreground mb-1">
          {c.id} · {c.group}{c.version ? ` · v${c.version}` : ""}
        </div>
        <h1 className="font-serif-display text-3xl text-ink">{c.title}</h1>
        <div className="flex flex-wrap items-center gap-2 mt-3">
          <SeverityBadge sev={c.severity} />
          <span className={`mono text-[10px] uppercase px-2 py-0.5 ${c.executable ? "bg-good/10 text-good" : "bg-secondary text-muted-foreground"}`}>
            {c.executable ? "Executable" : "Not executable"}
          </span>
          {c.owner && (
            <span className="mono text-[10px] uppercase text-muted-foreground">Owner · {c.owner}</span>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiTile testid="ctrl-kpi-runs" tone="info" label="Run History" value={s.run_count ?? 0} />
        <KpiTile testid="ctrl-kpi-tested" tone="ink" label="Latest Tested" value={s.latest_tested ?? 0} />
        <KpiTile testid="ctrl-kpi-failed" tone="crit" label="Latest Failed" value={s.latest_failed ?? 0} />
        <KpiTile testid="ctrl-kpi-exposure" tone="warn" label="Latest Exposure" value={fmtINR(s.monetary_exposure || 0)} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Definition" title="Control Spec" />
          <table className="tbl">
            <tbody>
              {[
                ["Control ID", c.id],
                ["Group", c.group],
                ["Severity", c.severity],
                ["Version", c.version || "—"],
                ["Population", c.population || "—"],
                ["Mode", c.mode || "—"],
                ["Tolerance", c.tolerance || "—"],
                ["Owner", c.owner || "—"],
                ["Formula", c.formula || "—"],
                ["Blocked", c.blocked_reason || "—"],
              ].map(([k, v]) => (
                <tr key={k}>
                  <td className="mono text-[11px] uppercase text-muted-foreground w-36">{k}</td>
                  <td className="text-sm font-medium break-words">{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card>
          <CardHeader eyebrow="Latest Run" title={latest ? latest.id : "No runs yet"} />
          {latest ? (
            <div className="p-5 space-y-3 text-sm">
              <div className="flex items-center gap-2">
                <StatusPill status={latest.status || "executed"} />
                <span className="mono text-[10px] uppercase text-muted-foreground">
                  {latest.run_at ? new Date(latest.run_at).toLocaleString("en-IN") : "—"}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <div className="eyebrow mb-0.5">Tested</div>
                  <div className="tabular-nums font-medium">{latest.tested ?? 0}</div>
                </div>
                <div>
                  <div className="eyebrow mb-0.5">Passed</div>
                  <div className="tabular-nums font-medium text-good">{latest.passed ?? 0}</div>
                </div>
                <div>
                  <div className="eyebrow mb-0.5">Failed</div>
                  <div className="tabular-nums font-medium text-crit">{latest.failed ?? 0}</div>
                </div>
              </div>
              <Link
                to={`/controls/runs/${latest.id}`}
                className="mono text-[11px] uppercase text-primary hover:underline inline-block"
                data-testid="control-detail-open-latest-run"
              >
                Open run detail →
              </Link>
            </div>
          ) : (
            <EmptyState
              title="No control runs"
              hint="Run the control library to generate execution history for this control."
              to="/controls/runs"
              actionLabel="Open Control Runs →"
              className="py-8"
            />
          )}
        </Card>
      </div>

      <Card className="p-5">
        <CardHeader
          eyebrow="Execution"
          title="Run History"
          right={<span className="mono text-[10px] uppercase text-muted-foreground">{(data.runs || []).length} shown</span>}
        />
        {(data.runs || []).length ? (
          <DataTable
            testidPrefix="ctrl-detail-runs"
            rows={data.runs}
            searchKeys={["id", "week", "status"]}
            onRowClick={(r) => nav(`/controls/runs/${r.id}`)}
            columns={[
              {
                key: "id",
                label: "Run ID",
                render: (r) => (
                  <Link to={`/controls/runs/${r.id}`} className="mono text-[11px] text-primary hover:underline" onClick={(e) => e.stopPropagation()}>
                    {r.id}
                  </Link>
                ),
              },
              { key: "week", label: "Week", render: (r) => <span className="mono text-[11px] uppercase">{r.week}</span> },
              { key: "status", label: "Status", render: (r) => <StatusPill status={r.status || "executed"} /> },
              { key: "tested", label: "Tested", align: "right" },
              { key: "passed", label: "Passed", align: "right", render: (r) => <span className="text-good">{r.passed}</span> },
              { key: "failed", label: "Failed", align: "right", render: (r) => <span className="text-crit font-medium">{r.failed}</span>, sortable: true },
              {
                key: "run_at",
                label: "Run At",
                render: (r) => (
                  <span className="mono text-[10px] text-muted-foreground">
                    {r.run_at ? new Date(r.run_at).toLocaleString("en-IN") : "—"}
                  </span>
                ),
              },
            ]}
            initialSort={{ key: "failed", dir: "desc" }}
          />
        ) : (
          <EmptyState title="No runs" hint="Execute controls from Control Runs." to="/controls/runs" actionLabel="Run controls →" className="py-8" />
        )}
      </Card>

      <Card className="p-5">
        <CardHeader
          eyebrow="Exceptions"
          title="Linked Exceptions"
          right={
            <Link to={`/exceptions?control_id=${encodeURIComponent(c.id)}`} className="mono text-[10px] uppercase text-primary hover:underline">
              View all →
            </Link>
          }
        />
        {(data.exceptions || []).length ? (
          <DataTable
            testidPrefix="ctrl-detail-exc"
            rows={data.exceptions}
            searchKeys={["id", "party", "entity"]}
            onRowClick={(r) => nav(`/exceptions/${r.id}`)}
            columns={[
              {
                key: "id",
                label: "Exception",
                render: (r) => (
                  <Link to={`/exceptions/${r.id}`} className="mono text-[11px] text-primary hover:underline" onClick={(e) => e.stopPropagation()}>
                    {r.id}
                  </Link>
                ),
              },
              { key: "party", label: "Party", render: (r) => <span className="text-sm truncate max-w-[180px] block">{r.party}</span> },
              { key: "entity", label: "Entity", render: (r) => <span className="text-sm">{entityName(r)}</span> },
              { key: "severity", label: "Severity", render: (r) => <SeverityBadge sev={r.severity} /> },
              { key: "status", label: "Status", render: (r) => <StatusPill status={r.status} /> },
              {
                key: "net_after_provision",
                label: "Net After Prov.",
                align: "right",
                render: (r) => fmtINR(r.net_after_provision),
                sortable: true,
              },
            ]}
            initialSort={{ key: "net_after_provision", dir: "desc" }}
          />
        ) : (
          <EmptyState title="No exceptions" hint="No open exception records are linked to this control." className="py-8" />
        )}
      </Card>

      <Card className="p-5">
        <CardHeader
          eyebrow="Latest Failures"
          title="Failed Records"
          right={<span className="mono text-[10px] uppercase text-muted-foreground">{(data.failed_records || []).length} shown</span>}
        />
        {(data.failed_records || []).length ? (
          <DataTable
            testidPrefix="ctrl-detail-fails"
            rows={data.failed_records}
            searchKeys={["party", "entity", "reason"]}
            columns={[
              {
                key: "party",
                label: "Party",
                render: (r) =>
                  r.party_id ? (
                    <Link to={`/parties/${r.party_id}`} className="text-sm text-primary hover:underline">{r.party || r.party_id}</Link>
                  ) : (
                    <span className="text-sm">{r.party || "—"}</span>
                  ),
              },
              { key: "entity", label: "Entity", render: (r) => <span className="text-sm">{entityName(r)}</span> },
              { key: "reason", label: "Reason", render: (r) => <span className="text-xs text-foreground/80">{r.reason}</span> },
              { key: "exposure", label: "Exposure", align: "right", render: (r) => fmtINR(r.exposure), sortable: true },
            ]}
            initialSort={{ key: "exposure", dir: "desc" }}
          />
        ) : (
          <EmptyState title="No failed records" hint="Latest run had no exception rows, or controls have not been run yet." className="py-8" />
        )}
      </Card>
    </div>
  );
}
