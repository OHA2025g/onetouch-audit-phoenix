import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, CardHeader, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { Play, Bot } from "lucide-react";
import { toast } from "sonner";

export default function SlaTracker() {
  const [s, setS] = useState(null);
  const load = () => api.get("/sla/status").then(r => setS(r.data));
  useEffect(() => { load(); }, []);
  const runMonitor = async () => {
    const { data } = await api.post("/sla/run-monitor");
    toast.success(`SLA monitor: ${data.triggered} new alerts`);
    load();
  };
  const runWatcher = async () => {
    try {
      const { data } = await api.post("/agents/run", {
        agent: "sla_watch",
        goal: "SLA / escalation watch pass",
        params: {},
      });
      toast.success(`SLA watcher: ${(data.run.proposed_actions || []).length} actions proposed`);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Watcher failed");
    }
  };
  if (!s) return <Loading/>;
  return (
    <div data-testid="sla-tracker" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Action Command Center" title="SLA Tracker" right={
        <div className="flex gap-2">
          <button onClick={runWatcher} className="mono text-[11px] uppercase border border-border px-3 py-2 hover:border-primary flex items-center gap-1" data-testid="sla-agent-watch"><Bot size={11}/> Agent watch</button>
          <Link to="/agents?agent=sla_watch" className="mono text-[11px] uppercase border border-border px-3 py-2 hover:border-primary">Workbench</Link>
          <button onClick={runMonitor} className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 hover:brightness-110 flex items-center gap-1" data-testid="sla-run-monitor"><Play size={11}/> Run SLA Monitor</button>
        </div>
      }/>
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <KpiTile tone="good" label="On Track" value={s.on_track}/>
        <KpiTile tone="info" label="Warning (50%)" value={s.warning}/>
        <KpiTile tone="warn" label="Pre-Breach (75-100%)" value={s.pre_breach}/>
        <KpiTile tone="crit" label="Breached" value={s.breached}/>
        <KpiTile tone="crit" label="Critical Breach (>150%)" value={s.critical_breach}/>
        <KpiTile tone="ink" label="Closed" value={s.closed}/>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="SLA Policy" title="Rules by Priority"/>
          <table className="tbl">
            <thead><tr><th>Priority</th><th>Calendar Days</th><th>Review</th><th>Closure</th></tr></thead>
            <tbody>{Object.entries(s.rules).map(([k, v]) => (
              <tr key={k}><td className="mono text-[11px] uppercase font-medium">{k}</td><td>{v.calendar_days}d</td><td>{v.review_days}d</td><td>{v.closure_days}d</td></tr>
            ))}</tbody>
          </table>
        </Card>
        <Card>
          <CardHeader eyebrow="Escalation Matrix" title="Threshold Levels"/>
          <table className="tbl">
            <thead><tr><th>Level</th><th>Threshold</th><th>Recipients</th></tr></thead>
            <tbody>{s.matrix.map(m => (
              <tr key={m.level}><td className="mono text-[11px] uppercase font-medium">{m.level}</td><td className="mono">{m.threshold}%</td><td className="text-xs">{m.recipients.join(", ")}</td></tr>
            ))}</tbody>
          </table>
        </Card>
      </div>
    </div>
  );
}
