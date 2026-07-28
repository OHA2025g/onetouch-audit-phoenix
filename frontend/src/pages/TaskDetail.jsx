import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, CardHeader, KpiTile, SeverityBadge, RiskBadge, StatusPill, SLAIndicator, Eyebrow } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { ArrowLeft, Send, AlertTriangle, Upload, MessageSquare, CheckCircle2, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { useAuth } from "@/lib/auth";

export default function TaskDetail() {
  const { tid } = useParams();
  const [d, setD] = useState(null);
  const [comment, setComment] = useState("");
  const [users, setUsers] = useState([]);
  const [evidence, setEvidence] = useState({ name: "", doc_type: "Email trail", note: "" });
  const [ptp, setPtp] = useState({ promised_amount: "", promised_date: "", channel: "verbal", note: "" });
  const [promises, setPromises] = useState([]);
  const [nbaHint, setNbaHint] = useState(null);
  const { user } = useAuth();

  const load = () => {
    api.get(`/tasks/${tid}`).then((r) => setD(r.data));
    api.get("/promises", { params: { task_id: tid, limit: 20 } }).then((r) => setPromises(r.data.items || [])).catch(() => {});
  };
  useEffect(() => { load(); api.get("/auth/users").then(r => setUsers(r.data.users)); }, [tid]);

  if (!d) return <Loading/>;
  const t = d.task;

  const escalate = async () => {
    const reason = prompt("Escalation reason?", "SLA approaching; evidence blocked");
    if (!reason) return;
    await api.post(`/tasks/${t.id}/escalate`, { reason, target_level: t.sla_consumed_pct >= 100 ? "L4" : "L3" });
    toast.success("Escalated");
    load();
  };

  const addComment = async () => {
    if (!comment.trim()) return;
    await api.post(`/tasks/${t.id}/comments`, { body: comment });
    setComment(""); load();
  };

  const uploadEvidence = async () => {
    if (!evidence.name) return toast.error("Document name required");
    const { data } = await api.post(`/tasks/${t.id}/evidence`, evidence);
    toast.success("Evidence uploaded");
    await api.post(`/evidence/${data.evidence.id}/ai-review`);
    setEvidence({ name: "", doc_type: "Email trail", note: "" });
    load();
  };

  const updateStatus = async (status) => {
    await api.patch(`/tasks/${t.id}`, { status });
    toast.success(`Status → ${status}`);
    load();
  };

  const assignTo = async (field, val) => {
    await api.post(`/tasks/${t.id}/assign`, { [field]: val });
    toast.success("Assigned");
    load();
  };

  const capturePtp = async () => {
    if (!ptp.promised_date) return toast.error("Promised date required");
    try {
      await api.post("/promises", {
        task_id: t.id,
        promised_date: ptp.promised_date,
        promised_amount: ptp.promised_amount ? Number(ptp.promised_amount) : null,
        channel: ptp.channel,
        note: ptp.note,
      });
      toast.success("PTP captured");
      setPtp({ promised_amount: "", promised_date: "", channel: "verbal", note: "" });
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "PTP failed");
    }
  };

  const recommendNba = async () => {
    try {
      const r = await api.post("/nba/recommend", { task_id: t.id });
      const rec = (r.data.items || [])[0];
      setNbaHint(rec || null);
      toast.success(rec ? `NBA: ${rec.action_type}` : "No NBA");
    } catch (e) {
      toast.error(e.response?.data?.detail || "NBA failed");
    }
  };

  const executeNba = async () => {
    if (!nbaHint?.id) return;
    try {
      await api.post(`/nba/${nbaHint.id}/approve`);
      toast.success("NBA approved/executed");
      setNbaHint({ ...nbaHint, status: "executed" });
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Execute failed");
    }
  };

  const extractPtp = async () => {
    try {
      const r = await api.get(`/promises/extract/${t.id}`);
      const c = (r.data.candidates || [])[0];
      if (!c) return toast.message("No PTP hints in comments");
      if (!c.promised_date) return toast.message("Found hint but no date - capture manually");
      await api.post("/promises/extract/confirm", {
        task_id: t.id,
        promised_date: c.promised_date,
        promised_amount: c.promised_amount,
        note: c.note,
        source_comment_id: c.source_comment_id,
      });
      toast.success("Extracted PTP confirmed");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Extract failed");
    }
  };

  const userMap = Object.fromEntries(users.map(u => [u.id, u]));

  return (
    <div data-testid="task-detail" className="space-y-6 fade-up">
      <Link to="/tasks/my" className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1 hover:text-ink"><ArrowLeft size={11}/> Back</Link>

      {/* Header */}
      <div className="border-b border-border pb-5">
        <div className="mono text-[11px] uppercase text-muted-foreground mb-1">{t.id} · linked to {t.exception_id}</div>
        <div className="flex items-end justify-between gap-4 flex-wrap">
          <h1 className="font-serif-display text-3xl tracking-tight max-w-3xl">{t.title}</h1>
          <div className="flex items-center gap-2"><RiskBadge band={t.risk_level}/><SeverityBadge sev={t.severity}/><StatusPill status={t.status}/></div>
        </div>
        <p className="text-muted-foreground text-sm mt-3 max-w-3xl">{t.description}</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiTile tone="info" label="Priority" value={t.priority}/>
        <KpiTile tone="warn" label="SLA Consumed" value={`${t.sla_consumed_pct}%`} sub={t.escalation_level}/>
        <KpiTile tone="crit" label="Escalation" value={t.escalation_level}/>
        <KpiTile tone="good" label="Evidence Score" value={`${t.evidence_sufficiency_score}/100`}/>
      </div>

      {/* Action Bar */}
      <Card className="p-4 flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-3">
          <Eyebrow>SLA Timeline</Eyebrow>
          <div className="w-48"><SLAIndicator pct={t.sla_consumed_pct} escalation={t.escalation_level}/></div>
          <span className="mono text-[10px] text-muted-foreground uppercase">Due {new Date(t.sla_due).toLocaleDateString("en-IN")}</span>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={escalate} className="mono text-[10px] uppercase border border-red-300 text-red-700 px-2 py-1.5 hover:bg-red-50 flex items-center gap-1" data-testid="task-escalate"><AlertTriangle size={11}/> Escalate</button>
          <button onClick={recommendNba} className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary flex items-center gap-1" data-testid="task-nba"><Sparkles size={11}/> NBA</button>
          {t.status !== "Closed" && <>
            <button onClick={() => updateStatus("In Review")} className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary" data-testid="task-submit-review">Submit for Review</button>
            <button onClick={() => updateStatus("Closed")} className="mono text-[10px] uppercase bg-emerald-600 text-white px-2 py-1.5 hover:bg-emerald-700 flex items-center gap-1" data-testid="task-close"><CheckCircle2 size={11}/> Close Task</button>
          </>}
          {t.status === "Closed" && <button onClick={() => updateStatus("Open")} className="mono text-[10px] uppercase border border-amber-300 text-warn px-2 py-1.5 hover:bg-amber-50" data-testid="task-reopen">Reopen</button>}
        </div>
      </Card>

      {nbaHint && (
        <Card className="p-4 flex items-center justify-between gap-3 flex-wrap border-blue-200 bg-primary/5/40" data-testid="task-nba-hint">
          <div className="text-sm">
            <span className="mono text-[10px] uppercase text-muted-foreground">NBA · {nbaHint.id}</span>
            <div className="font-medium mt-0.5">{nbaHint.action_type} → {nbaHint.owner_role} · due {nbaHint.due_date}</div>
            <div className="text-xs text-muted-foreground mt-1">{nbaHint.rationale}</div>
          </div>
          {nbaHint.status === "proposed" && (
            <button type="button" onClick={executeNba} className="mono text-[10px] uppercase bg-emerald-600 text-white px-3 py-1.5">Execute</button>
          )}
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Financial + Assignment Chain */}
        <div className="space-y-6 lg:col-span-1">
          <Card>
            <CardHeader eyebrow="Financial Context" title="Exposure"/>
            <table className="tbl">
              <tbody>
                <tr><td className="mono text-[10px] uppercase">Entity</td><td>{entityName(t)}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Party</td><td className="font-medium">{t.party}</td></tr>
                <tr><td className="mono text-[10px] uppercase">T-Code</td><td className="mono text-xs">{t.tcode}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Total O/s</td><td>{fmtINR(t.financial.total_outstanding)}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Net O/s</td><td>{fmtINR(t.financial.net_os)}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Provision</td><td>{fmtINR(t.financial.provision)}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Net After Prov.</td><td className="font-medium text-red-700">{fmtINR(t.financial.net_after_provision)}</td></tr>
                <tr><td className="mono text-[10px] uppercase">Risk Score</td><td>{t.financial.risk_score}/100</td></tr>
              </tbody>
            </table>
          </Card>

          <Card>
            <CardHeader eyebrow="Phase 2" title="Promise to pay"/>
            <div className="p-5 space-y-2">
              <input
                type="date"
                value={ptp.promised_date}
                onChange={(e) => setPtp({ ...ptp, promised_date: e.target.value })}
                className="w-full border border-border px-2 py-1.5 text-xs"
                data-testid="ptp-date"
              />
              <input
                type="number"
                value={ptp.promised_amount}
                onChange={(e) => setPtp({ ...ptp, promised_amount: e.target.value })}
                placeholder="Amount (INR)"
                className="w-full border border-border px-2 py-1.5 text-xs"
                data-testid="ptp-amount"
              />
              <select
                value={ptp.channel}
                onChange={(e) => setPtp({ ...ptp, channel: e.target.value })}
                className="w-full border border-border px-2 py-1.5 text-xs mono uppercase"
              >
                {["verbal", "email", "whatsapp", "meeting"].map((c) => <option key={c}>{c}</option>)}
              </select>
              <button type="button" onClick={capturePtp} className="w-full mono text-[10px] uppercase bg-primary text-primary-foreground px-2 py-1.5" data-testid="ptp-capture">
                Capture PTP
              </button>
              <button type="button" onClick={extractPtp} className="w-full mono text-[10px] uppercase border border-border px-2 py-1.5" data-testid="ptp-extract">
                Extract from comments
              </button>
              {promises.length > 0 && (
                <div className="space-y-1 pt-2 border-t border-border">
                  {promises.map((p) => (
                    <div key={p.id} className="mono text-[10px] uppercase flex justify-between gap-2">
                      <span>{p.promised_date}</span>
                      <span className={p.status === "broken" ? "text-red-700" : ""}>{p.status}</span>
                    </div>
                  ))}
                  <Link to="/collections/promises" className="mono text-[10px] uppercase text-primary">All promises →</Link>
                </div>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader eyebrow="Assignment Chain" title="CFO → DH → TL → Delegate"/>
            <div className="p-5 space-y-2 text-sm">
              <AssignRow label="Department Head" value={t.department_head} users={users} onChange={v => assignTo("department_head", v)}/>
              <AssignRow label="Team Lead" value={t.team_lead} users={users} onChange={v => assignTo("team_lead", v)}/>
              <AssignRow label="Delegate" value={t.delegate} users={users} onChange={v => assignTo("delegate", v)}/>
              <div className="border-t border-border pt-2 mt-2">
                <div className="eyebrow mb-1">Current Owner</div>
                <div className="font-medium">{userMap[t.current_owner]?.name || t.current_owner}</div>
              </div>
            </div>
          </Card>
        </div>

        {/* Center: Evidence + Comments */}
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader eyebrow="Evidence" title={`Evidence (${d.evidence.length} uploaded · score ${t.evidence_sufficiency_score})`}/>
            <div className="p-5">
              <div className="flex flex-wrap gap-1.5 mb-3">{t.evidence_required.map(e => <span key={e} className="mono text-[10px] uppercase px-2 py-0.5 bg-secondary">{e}</span>)}</div>
              <div className="grid grid-cols-1 md:grid-cols-4 gap-2 mb-3">
                <input value={evidence.name} onChange={e => setEvidence({...evidence, name: e.target.value})} placeholder="Document name" className="border border-border px-2 py-1.5 text-xs col-span-2" data-testid="evidence-name"/>
                <select value={evidence.doc_type} onChange={e => setEvidence({...evidence, doc_type: e.target.value})} className="border border-border px-2 py-1.5 text-xs mono uppercase" data-testid="evidence-type">
                  {["Legal notice","Case file","F&F working","Settlement approval","Ledger reconciliation","Email trail","Call log","Payment commitment","Provision working","SD ledger","Waiver approval"].map(o => <option key={o}>{o}</option>)}
                </select>
                <button onClick={uploadEvidence} className="mono text-[10px] uppercase bg-primary text-primary-foreground px-3 py-1.5 hover:brightness-110 flex items-center justify-center gap-1" data-testid="evidence-upload"><Upload size={11}/> Upload + AI</button>
              </div>
              {d.evidence.length === 0 ? <div className="text-muted-foreground mono text-[10px] uppercase text-center py-4">No evidence yet</div> : (
                <div className="space-y-2">{d.evidence.map(ev => (
                  <div key={ev.id} className="border border-border p-3 flex items-start justify-between">
                    <div>
                      <div className="text-sm font-medium">{ev.name}</div>
                      <div className="mono text-[10px] uppercase text-muted-foreground">{ev.doc_type} · {new Date(ev.uploaded_at).toLocaleString("en-IN")}</div>
                      {ev.ai_review && <div className="text-xs text-foreground/80 mt-2 flex items-start gap-1"><Sparkles size={11} className="text-amber-600 mt-0.5"/>{ev.ai_review}</div>}
                    </div>
                    {ev.sufficiency_score !== null && <span className="mono text-[11px] tabular-nums px-2 py-1 bg-emerald-50 text-good">{ev.sufficiency_score}/100</span>}
                  </div>
                ))}</div>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader eyebrow="Comments" title={`Threaded Comments (${d.comments.length})`}/>
            <div className="p-5">
              <div className="space-y-2 mb-3 max-h-64 overflow-y-auto">{d.comments.length ? d.comments.map(c => (
                <div key={c.id} className="border border-border px-3 py-2">
                  <div className="flex items-center gap-2"><span className="font-medium text-sm">{c.author}</span><span className="mono text-[10px] uppercase text-muted-foreground">{c.author_role}</span><span className="mono text-[10px] text-muted-foreground">{new Date(c.at).toLocaleString("en-IN")}</span></div>
                  <div className="text-sm mt-1">{c.body}</div>
                </div>
              )) : <div className="text-muted-foreground mono text-[10px] uppercase text-center py-4">No comments yet</div>}</div>
              <div className="flex items-end gap-2">
                <textarea value={comment} onChange={e => setComment(e.target.value)} rows={2} placeholder="Add a comment…" className="flex-1 border border-border px-2 py-1.5 text-sm" data-testid="task-comment-input"/>
                <button onClick={addComment} className="mono text-[10px] uppercase bg-primary text-primary-foreground px-3 py-1.5 hover:bg-black flex items-center gap-1" data-testid="task-comment-submit"><Send size={11}/> Post</button>
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader eyebrow="Audit Trail" title={`Timeline (${d.audit_trail.length})`}/>
            <div className="p-5 max-h-72 overflow-y-auto">{d.audit_trail.length ? <div className="space-y-2">{d.audit_trail.map(a => (
              <div key={a.id} className="flex items-start gap-3 text-xs border-b border-border pb-2">
                <span className="mono text-[10px] text-muted-foreground w-32 shrink-0">{new Date(a.at).toLocaleString("en-IN")}</span>
                <span className="mono text-[10px] uppercase font-medium w-32 shrink-0">{a.event}</span>
                <span className="text-foreground/80 flex-1">{a.details}</span>
              </div>
            ))}</div> : <div className="text-muted-foreground mono text-[10px] uppercase text-center py-4">No events</div>}</div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function AssignRow({ label, value, users, onChange }) {
  const u = users.find(x => x.id === value);
  return (
    <div>
      <div className="eyebrow mb-1">{label}</div>
      <select value={value || ""} onChange={e => onChange(e.target.value)} className="w-full border border-border px-2 py-1.5 text-xs">
        <option value="">- Unassigned -</option>
        {users.map(x => <option key={x.id} value={x.id}>{x.name} · {x.role}</option>)}
      </select>
    </div>
  );
}
