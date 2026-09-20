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

export default function ControlRunDetail() {
  const { rid } = useParams();
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError("");
    api.get(`/controls/runs/${encodeURIComponent(rid)}`)
      .then((r) => { if (!cancelled) setData(r.data); })
      .catch((e) => {
        if (!cancelled) setError(e?.response?.data?.detail || e?.message || "Failed to load control run");
      });
    return () => { cancelled = true; };
  }, [rid]);

  if (error) {
    return (
      <LoadError
        message={error}
        onRetry={() => {
          setError("");
          setData(null);
          api.get(`/controls/runs/${encodeURIComponent(rid)}`)
            .then((r) => setData(r.data))
            .catch((e) => setError(e?.response?.data?.detail || "Failed to load control run"));
        }}
      />
    );
  }
  if (!data) return <Loading />;

  const run = data.run || {};
  const c = data.control || {};
  const cid = c.id || run.control_id;

  return (
    <div data-testid="control-run-detail" className="space-y-6 fade-up">
      <div className="flex flex-wrap items-center gap-3">
        <Link
          to="/controls/runs"
          className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink"
          data-testid="control-run-detail-back"
        >
          <ArrowLeft size={11} /> Control Runs
        </Link>
        {cid && (
          <Link
            to={`/controls/library/${encodeURIComponent(cid)}`}
            className="mono text-[11px] uppercase text-primary hover:underline"
            data-testid="control-run-open-control"
          >
            Open control →
          </Link>
        )}
      </div>

      <div className="border-b border-border pb-5">
        <div className="mono text-[11px] uppercase text-muted-foreground mb-1">
          {run.id} · {run.control_id}
          {run.control_version ? ` · v${run.control_version}` : ""}
        </div>
        <h1 className="font-serif-display text-3xl text-ink">{run.control_title || c.title}</h1>
        <div className="flex flex-wrap items-center gap-2 mt-3">
          <SeverityBadge sev={run.severity || c.severity} />
          <StatusPill status={run.status || "executed"} />
          <span className="mono text-[10px] uppercase text-muted-foreground">
            {run.run_at ? new Date(run.run_at).toLocaleString("en-IN") : "—"}
            {run.actor ? ` · ${run.actor}` : ""}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <KpiTile testid="run-kpi-tested" tone="ink" label="Tested" value={run.tested ?? 0} />
        <KpiTile testid="run-kpi-passed" tone="good" label="Passed" value={run.passed ?? 0} />
        <KpiTile testid="run-kpi-failed" tone="crit" label="Failed" value={run.failed ?? 0} />
        <KpiTile testid="run-kpi-exposure" tone="warn" label="Exposure" value={fmtINR(run.monetary_exposure || 0)} />
        <KpiTile testid="run-kpi-duration" tone="info" label="Duration" value={`${run.duration_ms ?? 0} ms`} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Run Context" title="Execution Details" />
          <table className="tbl">
            <tbody>
              {[
                ["Run ID", run.id],
                ["Control", run.control_id],
                ["Group", run.control_group || c.group],
                ["Week", run.week],
                ["Population", run.population || c.population || "—"],
                ["Formula", run.formula || c.formula || "—"],
                ["Tolerance", run.tolerance || c.tolerance || "—"],
                ["Mode", run.mode || "—"],
                ["Input hash", run.input_hash || "—"],
                ["Error", run.error || "—"],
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
          <CardHeader eyebrow="Control" title={c.title || run.control_title || "—"} />
          <div className="p-5 space-y-3 text-sm">
            <div>
              <div className="eyebrow mb-1">Library ID</div>
              {cid ? (
                <Link to={`/controls/library/${encodeURIComponent(cid)}`} className="mono text-xs text-primary hover:underline">
                  {cid}
                </Link>
              ) : (
                <div className="mono text-xs">—</div>
              )}
            </div>
            <div>
              <div className="eyebrow mb-1">Severity</div>
              <SeverityBadge sev={c.severity || run.severity} />
            </div>
            <div>
              <div className="eyebrow mb-1">Linked exceptions (sample)</div>
              <div className="tabular-nums font-medium">{(data.exceptions || []).length}</div>
            </div>
          </div>
        </Card>
      </div>

      <Card className="p-5">
        <CardHeader
          eyebrow="Failures"
          title="Failed Records"
          right={<span className="mono text-[10px] uppercase text-muted-foreground">{(data.failed_records || []).length} shown</span>}
        />
        {(data.failed_records || []).length ? (
          <DataTable
            testidPrefix="run-detail-fails"
            rows={data.failed_records}
            searchKeys={["party", "entity", "reason"]}
            columns={[
              {
                key: "party",
                label: "Party",
                render: (r) =>
                  r.party_id ? (
                    <Link to={`/parties/${r.party_id}`} className="text-sm text-primary hover:underline">
                      {r.party || r.party_id}
                    </Link>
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
          <EmptyState title="No failed records" hint="This run passed all tested rows, or failed detail was not captured." className="py-8" />
        )}
      </Card>

      <Card className="p-5">
        <CardHeader
          eyebrow="Exceptions"
          title="Related Exceptions"
          right={
            cid ? (
              <Link to={`/exceptions?control_id=${encodeURIComponent(cid)}`} className="mono text-[10px] uppercase text-primary hover:underline">
                View all →
              </Link>
            ) : null
          }
        />
        {(data.exceptions || []).length ? (
          <DataTable
            testidPrefix="run-detail-exc"
            rows={data.exceptions}
            searchKeys={["id", "party"]}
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
              { key: "party", label: "Party" },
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
          />
        ) : (
          <EmptyState title="No linked exceptions" hint="Exception register has no rows for this control." className="py-8" />
        )}
      </Card>
    </div>
  );
}
