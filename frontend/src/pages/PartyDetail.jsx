import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, CardHeader, KpiTile, RiskBadge, SeverityBadge, StatusPill, SLAIndicator } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { ArrowLeft, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function PartyDetail() {
  const { pid } = useParams();
  const [d, setD] = useState(null);
  const [summary, setSummary] = useState("");
  const [loading, setLoading] = useState(false);
  const [promises, setPromises] = useState([]);
  const [ptp, setPtp] = useState({ promised_amount: "", promised_date: "", channel: "verbal", note: "" });

  const load = () => {
    api.get(`/parties/${pid}`).then((r) => setD(r.data));
    api.get("/promises", { params: { party_id: pid, limit: 20 } }).then((r) => setPromises(r.data.items || [])).catch(() => {});
  };
  useEffect(() => { load(); }, [pid]);
  if (!d) return <Loading/>;
  const p = d.party;

  const aiSummary = async () => {
    setLoading(true);
    try { const { data } = await api.post("/ai/risk-summary", { party: p }); setSummary(data.summary); }
    catch { toast.error("AI failed"); } setLoading(false);
  };

  const capturePtp = async () => {
    if (!ptp.promised_date) return toast.error("Promised date required");
    const openTask = (d.tasks || []).find((t) => t.status !== "Closed");
    try {
      await api.post("/promises", {
        party_id: p.id,
        task_id: openTask?.id || undefined,
        promised_date: ptp.promised_date,
        promised_amount: ptp.promised_amount ? Number(ptp.promised_amount) : null,
        channel: ptp.channel,
        note: ptp.note,
      });
      toast.success("PTP captured");
      setPtp({ promised_amount: "", promised_date: "", channel: "verbal", note: "" });
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "PTP failed - need an open task for this party");
    }
  };

  return (
    <div data-testid="party-detail" className="space-y-6 fade-up">
      <Link to="/parties" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink"><ArrowLeft size={11}/> Back to register</Link>
      <div className="border-b border-border pb-5">
        <div className="mono text-[11px] uppercase text-muted-foreground tracking-wider mb-1">{entityName(p)} · {p.tcode}</div>
        <div className="flex items-end justify-between gap-4">
          <h1 className="font-serif-display text-4xl tracking-tight">{p.party}</h1>
          <div className="flex items-center gap-2"><RiskBadge band={p.risk_band}/><span className="mono text-[10px] uppercase text-muted-foreground">Score {p.risk_score}/100</span></div>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <KpiTile tone="ink" label="Total O/s" value={fmtINR(p.total)}/>
        <KpiTile tone="info" label="Prepayment" value={fmtINR(p.prepayment)}/>
        <KpiTile tone="info" label="Security Deposit" value={fmtINR(p.security_deposit)}/>
        <KpiTile tone="warn" label="Net O/s" value={fmtINR(p.net_os)}/>
        <KpiTile tone="crit" label="Net After Prov." value={fmtINR(p.net_after_provision)}/>
      </div>

      <Card>
        <CardHeader eyebrow="Ageing" title="Bucket Breakdown"/>
        <div className="overflow-x-auto"><table className="tbl">
          <thead><tr><th>Bucket</th>
            {["0-30","31-60","61-90","91-180","181-360","361-730","Above 730"].map(b => <th key={b}>{b}</th>)}
          </tr></thead>
          <tbody><tr>
            <td className="mono text-[11px] uppercase">Amount</td>
            {["b_0_30","b_31_60","b_61_90","b_91_180","b_181_360","b_361_730","b_above_730"].map((k, i) => (
              <td key={k} className={`tabular-nums ${i>=4?"text-crit":"text-foreground/80"}`}>{fmtINR(p[k])}</td>
            ))}
          </tr></tbody>
        </table></div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Status & Reason" title="Management Commentary"/>
          <div className="p-5 space-y-4 text-sm">
            <div><div className="eyebrow mb-1">IA Remark</div><div>{p.ia_remark || <span className="mono text-[10px] text-crit uppercase">missing</span>}</div></div>
            <div><div className="eyebrow mb-1">Reason for Outstanding</div><div className="text-foreground/80">{p.reason || <span className="mono text-[10px] text-crit uppercase">missing</span>}</div></div>
            <div><div className="eyebrow mb-1">Consider</div><div className="mono text-[11px] uppercase">{p.consider}</div></div>
          </div>
        </Card>
        <Card>
          <CardHeader eyebrow="AI Risk Summary" title="Mistral Risk Assessment" right={
            <button onClick={aiSummary} disabled={loading} className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary disabled:opacity-50 flex items-center gap-1" data-testid="party-ai-risk">
              <Sparkles size={11}/> {loading ? "Analyzing…" : (summary ? "Re-run" : "Generate")}
            </button>
          }/>
          <div className="p-5 text-sm leading-relaxed min-h-[100px]">{summary || <span className="mono text-[10px] uppercase text-muted-foreground">Run AI risk summary for this party.</span>}</div>
        </Card>
      </div>

      <Card data-testid="party-ptp">
        <CardHeader eyebrow="Phase 2 · PTP" title="Promise-to-pay" right={
          <Link to="/collections/promises" className="mono text-[10px] uppercase border border-border px-2 py-1">Tracker</Link>
        }/>
        <div className="p-5 grid grid-cols-1 md:grid-cols-4 gap-2">
          <input type="date" value={ptp.promised_date} onChange={(e) => setPtp({ ...ptp, promised_date: e.target.value })} className="border border-border px-2 py-1.5 text-xs" />
          <input type="number" value={ptp.promised_amount} onChange={(e) => setPtp({ ...ptp, promised_amount: e.target.value })} placeholder="Amount" className="border border-border px-2 py-1.5 text-xs" />
          <select value={ptp.channel} onChange={(e) => setPtp({ ...ptp, channel: e.target.value })} className="border border-border px-2 py-1.5 text-xs mono uppercase">
            {["verbal", "email", "whatsapp", "meeting"].map((c) => <option key={c}>{c}</option>)}
          </select>
          <button type="button" onClick={capturePtp} className="mono text-[10px] uppercase bg-primary text-primary-foreground px-2 py-1.5">Capture PTP</button>
          {promises.length > 0 && (
            <div className="md:col-span-4 space-y-1 border-t border-border pt-2">
              {promises.map((pr) => (
                <div key={pr.id} className="mono text-[10px] uppercase flex justify-between gap-2">
                  <span>{pr.id} · {pr.promised_date}</span>
                  <span className={pr.status === "broken" ? "text-crit" : ""}>{pr.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader eyebrow="Workflow" title={`Exceptions (${d.exceptions.length}) & Tasks (${d.tasks.length})`}/>
        <div className="grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x">
          <div>
            <table className="tbl"><thead><tr><th>Exception</th><th>Control</th><th>Severity</th></tr></thead>
              <tbody>{d.exceptions.length ? d.exceptions.map(e => (
                <tr key={e.id}><td><Link to={`/exceptions/${e.id}`} className="mono text-[11px] text-primary hover:underline">{e.id}</Link></td><td className="text-xs">{e.control_title}</td><td><SeverityBadge sev={e.severity}/></td></tr>
              )) : <tr><td colSpan={3} className="text-center text-muted-foreground py-6 mono text-xs uppercase">None</td></tr>}</tbody>
            </table>
          </div>
          <div>
            <table className="tbl"><thead><tr><th>Task</th><th>Status</th><th>SLA</th></tr></thead>
              <tbody>{d.tasks.length ? d.tasks.map(t => (
                <tr key={t.id}><td><Link to={`/tasks/${t.id}`} className="mono text-[11px] text-primary hover:underline">{t.id}</Link></td><td><StatusPill status={t.status}/></td><td><SLAIndicator pct={t.sla_consumed_pct} escalation={t.escalation_level}/></td></tr>
              )) : <tr><td colSpan={3} className="text-center text-muted-foreground py-6 mono text-xs uppercase">None</td></tr>}</tbody>
            </table>
          </div>
        </div>
      </Card>
    </div>
  );
}
