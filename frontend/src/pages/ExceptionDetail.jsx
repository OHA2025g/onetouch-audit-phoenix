import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, CardHeader, SeverityBadge, RiskBadge, StatusPill, EmptyState } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { ArrowLeft } from "lucide-react";

export default function ExceptionDetail() {
  const { eid } = useParams();
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/exceptions/${eid}`).then(r => setD(r.data)); }, [eid]);
  if (!d) return <Loading/>;
  const e = d.exception;
  return (
    <div data-testid="exception-detail" className="space-y-6 fade-up">
      <Link to="/exceptions" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink"><ArrowLeft size={11}/> Back</Link>
      <div className="border-b border-border pb-5">
        <div className="mono text-[11px] uppercase text-muted-foreground mb-1">{e.id} · {e.control_id}</div>
        <h1 className="font-serif-display text-3xl">{e.control_title}</h1>
        <div className="flex items-center gap-2 mt-3"><SeverityBadge sev={e.severity}/><RiskBadge band={e.risk_band}/><StatusPill status={e.status}/></div>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Financial Context" title="Exposure"/>
          <table className="tbl">
            <tbody>
              {[["Entity", entityName(e)],["Party", e.party],["T-Code", e.tcode],["Bucket", e.ageing_bucket],
                ["Total O/s", fmtINR(e.total_outstanding)],["Prepayment", fmtINR(e.prepayment)],
                ["Security Deposit", fmtINR(e.security_deposit)],["Net O/s", fmtINR(e.net_os)],
                ["Provision", fmtINR(e.provision)],["Net After Prov.", fmtINR(e.net_after_provision)]].map(([k,v]) => (
                <tr key={k}><td className="mono text-[11px] uppercase text-muted-foreground">{k}</td><td className="font-medium">{v}</td></tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card>
          <CardHeader eyebrow="Routing" title="Recommended Action"/>
          <div className="p-5 space-y-3 text-sm">
            <div><div className="eyebrow mb-1">Recommended Department</div><div className="mono text-xs uppercase">{e.recommended_department}</div></div>
            <div><div className="eyebrow mb-1">Reason</div><div>{e.reason}</div></div>
            <div><div className="eyebrow mb-1">IA Remark</div><div>{e.ia_remark || "-"}</div></div>
            <div><div className="eyebrow mb-1">Evidence Required</div><div className="flex flex-wrap gap-1.5 mt-1">{e.evidence_required.map(t => <span key={t} className="mono text-[10px] uppercase px-2 py-0.5 bg-secondary">{t}</span>)}</div></div>
          </div>
        </Card>
      </div>
      <Card>
        <CardHeader eyebrow="Linked Tasks" title={`${d.tasks.length} Task(s)`}/>
        <table className="tbl">
          <thead><tr><th>ID</th><th>Title</th><th>Status</th><th>Priority</th><th>SLA %</th></tr></thead>
          <tbody>{d.tasks.length ? d.tasks.map(t => (
            <tr key={t.id}><td><Link to={`/tasks/${t.id}`} className="mono text-[11px] text-primary hover:underline">{t.id}</Link></td>
              <td className="text-xs">{t.title}</td><td><StatusPill status={t.status}/></td>
              <td className="mono text-[10px] uppercase">{t.priority}</td>
              <td className="mono tabular-nums">{t.sla_consumed_pct}%</td></tr>
          )) : (
            <tr>
              <td colSpan={5} className="p-0">
                <EmptyState
                  title="No tasks yet"
                  hint="Open Workflow Automation to run controls that create linked tasks for this exception."
                  to="/workflow"
                  actionLabel="Open Workflow →"
                  className="py-8"
                />
              </td>
            </tr>
          )}</tbody>
        </table>
      </Card>
    </div>
  );
}
