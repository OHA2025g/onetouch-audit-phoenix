import React, { useEffect, useState } from "react";
import { api, downloadExport, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { KpiTile, SectionHeader, Card, CardHeader, RiskBadge, PrimaryButton, SecondaryButton, EmptyState } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { Sparkles, FileDown, Bot } from "lucide-react";
import { toast } from "sonner";
import { Link } from "react-router-dom";

export default function AuditCommittee() {
  const [d, setD] = useState(null);
  const [memo, setMemo] = useState("");
  const [loading, setLoading] = useState(false);
  const [agentBrief, setAgentBrief] = useState(null);
  const [error, setError] = useState("");

  const load = () => {
    setError("");
    setD(null);
    api.get("/reports/audit-committee")
      .then((r) => setD(r.data))
      .catch(() => setError("Failed to load audit committee pack - sign in again if session expired"));
  };

  useEffect(() => { load(); }, []);

  const genMemo = async () => {
    if (!d) return;
    setLoading(true);
    try {
      const { data: m } = await api.post("/ai/cfo-memo", d);
      setMemo(m.memo);
    } catch { toast.error("Memo generation failed"); }
    setLoading(false);
  };

  const runAcAgent = async () => {
    setLoading(true);
    try {
      const { data } = await api.post("/agents/run", { agent: "ac_pack", goal: "Assemble Audit Committee pack" });
      setAgentBrief(data.run);
      toast.success("AC pack agent ready");
    } catch { toast.error("AC agent failed"); }
    setLoading(false);
  };

  if (error) return <LoadError message={error} onRetry={load} />;
  if (!d) return <Loading/>;
  return (
    <div data-testid="audit-committee-pack" className="space-y-8 fade-up">
      <SectionHeader
        eyebrow="Board Reporting"
        title="Audit Committee Pack"
        right={
        <div className="flex gap-2 flex-wrap">
          <SecondaryButton onClick={runAcAgent} disabled={loading} data-testid="ac-agent"><Bot size={11}/> Agent pack</SecondaryButton>
          <SecondaryButton as={Link} to="/agents?agent=ac_pack">Workbench</SecondaryButton>
          <PrimaryButton onClick={async () => {
            try {
              await downloadExport("/exports/audit-committee.pdf", "onetouch-audit-committee.pdf", {});
              toast.success("PDF downloaded");
            } catch {
              toast.error("PDF export failed");
            }
          }} data-testid="ac-export"><FileDown size={11}/> PDF</PrimaryButton>
        </div>
      }/>

      {agentBrief && (
        <Card className="p-5 space-y-2">
          <div className="eyebrow">Agent brief</div>
          <div className="text-sm">{agentBrief.brief}</div>
          <ul className="list-disc pl-4 text-sm text-foreground/80 space-y-1">
            {(agentBrief.insights || []).slice(0, 8).map((i) => <li key={i}>{i}</li>)}
          </ul>
        </Card>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiTile testid="ac-critical" tone="crit" label="Critical Exposure" value={fmtINR(d.critical_exposure)} sub={`${d.critical_count} cases`}/>
        <KpiTile testid="ac-litigation" tone="crit" label="Litigation Exposure" value={fmtINR(d.litigation_exposure)} sub={`${d.litigation_cases} cases`}/>
        <KpiTile testid="ac-fnf" tone="warn" label="F&F / Brand Exit" value={fmtINR(d.fnf_exposure)} sub={`${d.fnf_cases} cases`}/>
        <KpiTile testid="ac-sla" tone="crit" label="SLA Breached" value={d.breached_sla} sub="Open tasks"/>
        <KpiTile testid="ac-waiver" tone="warn" label="Waiver Discussions" value={fmtINR(d.waiver_exposure)} sub={`${d.waiver_cases} cases`}/>
        <KpiTile testid="ac-veryhigh" tone="warn" label="Very High Risk" value={d.very_high_count}/>
        <KpiTile testid="ac-noreason" tone="warn" label="Missing Reason" value={d.missing_reason}/>
        <KpiTile testid="ac-noremark" tone="warn" label="Missing IA Remark" value={d.missing_ia_remark}/>
        <KpiTile testid="ac-ptp-open" tone="info" label="PTP Open" value={d.ptp_open ?? 0}/>
        <KpiTile testid="ac-ptp-broken" tone="crit" label="PTP Broken" value={d.ptp_broken ?? 0} sub={`${d.ptp_fulfilled ?? 0} fulfilled`}/>
        <KpiTile testid="ac-prov-recs" tone="warn" label="Provision Recs Proposed" value={d.provision_recs_proposed ?? 0} sub={`${d.provision_recs_approved ?? 0} approved`}/>
        <KpiTile testid="ac-forecast-base" tone="info" label="Forecast Base Cash" value={d.forecast_base != null ? fmtINR(d.forecast_base) : "-"} sub="Phase 4 rules"/>
      </div>

      {(d.top_broken_promises || []).length > 0 && (
        <Card>
          <CardHeader eyebrow="Phase 2 · PTP" title="Broken promises on file" right={
            <Link to="/collections/promises" className="mono text-[10px] uppercase border border-border px-2 py-1">Tracker</Link>
          }/>
          <table className="tbl">
            <thead><tr><th>Party</th><th>Promised</th><th>Amount</th><th>Task</th></tr></thead>
            <tbody>
              {d.top_broken_promises.map((p) => (
                <tr key={p.id}>
                  <td>{p.party}</td>
                  <td className="mono text-xs">{p.promised_date}</td>
                  <td className="tabular-nums">{p.promised_amount != null ? fmtINR(p.promised_amount) : "-"}</td>
                  <td>{p.task_id ? <Link className="mono text-xs text-primary" to={`/tasks/${p.task_id}`}>{p.task_id}</Link> : "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {((d.top_provision_recs || []).length > 0 || d.forecast) && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader eyebrow="Phase 4 · Provision" title="Top provision recommendations" right={
              <Link to="/provision" className="mono text-[10px] uppercase border border-border px-2 py-1">Open</Link>
            }/>
            {(d.top_provision_recs || []).length ? (
              <table className="tbl">
                <thead><tr><th>Party</th><th>Band</th><th>Gap</th><th>Status</th></tr></thead>
                <tbody>
                  {d.top_provision_recs.map((r) => (
                    <tr key={r.id}>
                      <td>{r.party}</td>
                      <td className="text-xs">{r.band}</td>
                      <td className="tabular-nums text-crit">{fmtINR(r.gap)}</td>
                      <td className="mono text-[10px] uppercase">{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="p-4 text-sm text-muted-foreground">No proposed recs - run band engine on Provision page.</p>
            )}
          </Card>
          <Card>
            <CardHeader eyebrow="Phase 4 · Forecast" title="Cash recovery scenarios" right={
              <Link to="/forecast" className="mono text-[10px] uppercase border border-border px-2 py-1">Open</Link>
            }/>
            {d.forecast ? (
              <div className="p-4 grid grid-cols-3 gap-3">
                <KpiTile tone="info" label="Best" value={fmtINR(d.forecast_best)} />
                <KpiTile tone="warn" label="Base" value={fmtINR(d.forecast_base)} />
                <KpiTile tone="crit" label="Downside" value={fmtINR(d.forecast_downside)} />
              </div>
            ) : (
              <EmptyState
                title="No forecast run yet"
                hint="Generate cash recovery scenarios on the Forecast page."
                to="/forecast"
                actionLabel="Open Forecast →"
                className="py-6"
              />
            )}
          </Card>
        </div>
      )}

      <Card>
        <CardHeader eyebrow="CFO Memo" title="AI-Generated Audit Committee Memo" right={
          <button onClick={genMemo} disabled={loading} className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary disabled:opacity-50 flex items-center gap-1" data-testid="ac-gen-memo">
            <Sparkles size={11}/> {loading ? "Drafting…" : (memo ? "Re-draft" : "Draft memo")}
          </button>
        }/>
        <div className="p-6 text-[14px] leading-relaxed whitespace-pre-wrap">
          {memo || <span className="text-muted-foreground mono text-xs uppercase">Press "Draft memo" to generate a board-ready memo via Mistral AI.</span>}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Top Litigation" title="Top Litigation Cases by Net Exposure"/>
          <table className="tbl">
            <thead><tr><th>Party</th><th>Entity</th><th>Risk</th><th>Net After Prov.</th></tr></thead>
            <tbody>{d.top_litigation.map(p => (
              <tr key={p.id}><td>{p.party}</td><td className="text-sm text-foreground/80">{entityName(p)}</td><td><RiskBadge band={p.risk_band}/></td><td className="tabular-nums">{fmtINR(p.net_after_provision)}</td></tr>
            ))}</tbody>
          </table>
        </Card>
        <Card>
          <CardHeader eyebrow="Critical Concentration" title="Top Critical / Very High"/>
          <table className="tbl">
            <thead><tr><th>Party</th><th>Entity</th><th>Risk</th><th>Net After Prov.</th></tr></thead>
            <tbody>{d.top_critical.map(p => (
              <tr key={p.id}><td>{p.party}</td><td className="text-sm text-foreground/80">{entityName(p)}</td><td><RiskBadge band={p.risk_band}/></td><td className="tabular-nums">{fmtINR(p.net_after_provision)}</td></tr>
            ))}</tbody>
          </table>
        </Card>
      </div>
    </div>
  );
}
