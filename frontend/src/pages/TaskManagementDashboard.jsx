import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import {
  PageHeader,
  KpiTile,
  Card,
  CardHeader,
  StatusPill,
  SeverityBadge,
  SLAIndicator,
  PrimaryButton,
  SecondaryButton,
  EmptyState,
} from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { ClipboardList, Timer, Megaphone, Network, RefreshCw } from "lucide-react";

function QueueTable({ rows, emptyHint, onOpen }) {
  if (!rows?.length) {
    return <EmptyState title="No items in this queue" hint={emptyHint} className="py-8" />;
  }
  return (
    <div className="overflow-x-auto">
      <table className="tbl w-full">
        <thead>
          <tr>
            <th>ID</th>
            <th className="text-left">Party / Title</th>
            <th>Dept</th>
            <th>Pri</th>
            <th>Status</th>
            <th>SLA</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t) => (
            <tr
              key={t.id}
              className="cursor-pointer hover:bg-secondary/40"
              onClick={() => onOpen(t.id)}
              data-testid={`task-dash-row-${t.id}`}
            >
              <td className="mono text-[11px] text-primary">{t.id}</td>
              <td className="text-left">
                <div className="text-xs font-medium text-ink">{t.party}</div>
                <div className="text-[11px] text-muted-foreground line-clamp-1">{t.title}</div>
              </td>
              <td className="mono text-[10px] uppercase text-muted-foreground">{t.department}</td>
              <td>
                <span
                  className={`mono text-[10px] uppercase font-medium ${
                    t.priority === "P1" ? "text-crit" : t.priority === "P2" ? "text-warn" : "text-muted-foreground"
                  }`}
                >
                  {t.priority}
                </span>
              </td>
              <td>
                <div className="flex items-center gap-1">
                  <StatusPill status={t.status} />
                  {t.severity && <SeverityBadge sev={t.severity} />}
                </div>
              </td>
              <td>
                <SLAIndicator pct={t.sla_consumed_pct} escalation={t.escalation_level} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function TaskManagementDashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const nav = useNavigate();

  const load = () => {
    setError("");
    setLoading(true);
    api
      .get("/dashboard/tasks")
      .then((r) => setData(r.data))
      .catch(() => setError("Failed to load task dashboard - sign in again if session expired"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  if (error && !data) return <LoadError message={error} onRetry={load} />;
  if (loading && !data) return <Loading />;
  if (!data) return <Loading />;

  const k = data.kpis || {};
  const queues = data.queues || {};

  return (
    <div data-testid="task-management-dashboard" className="space-y-8 fade-up">
      <PageHeader
        eyebrow="Action Command Center"
        title="Task Management"
        subtitle="Remediation workload, SLA risk, escalations, and evidence gaps across the task registry"
        right={
          <>
            <SecondaryButton as={Link} to="/tasks/my" data-testid="tmd-my-tasks">
              <ClipboardList size={11} /> My Tasks
            </SecondaryButton>
            <SecondaryButton as={Link} to="/sla" data-testid="tmd-sla">
              <Timer size={11} /> SLA Tracker
            </SecondaryButton>
            <SecondaryButton as={Link} to="/escalation" data-testid="tmd-escalation">
              <Megaphone size={11} /> Escalations
            </SecondaryButton>
            <SecondaryButton as={Link} to="/tasks/delegate-board" data-testid="tmd-board">
              <Network size={11} /> Board
            </SecondaryButton>
            <PrimaryButton type="button" onClick={load} data-testid="tmd-refresh">
              <RefreshCw size={11} /> Refresh
            </PrimaryButton>
          </>
        }
      />

      <div>
        <div className="eyebrow mb-3">Workload KPIs</div>
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
          <KpiTile testid="tmd-kpi-open" tone="info" label="Open Tasks" value={k.open_tasks} sub={`${k.total || 0} total`} to="/tasks" />
          <KpiTile testid="tmd-kpi-mine" tone="ink" label="My Open Tasks" value={k.my_tasks} to="/tasks/my" />
          <KpiTile testid="tmd-kpi-review" tone="warn" label="In Review" value={k.in_review} to="/tasks?status=In%20Review" />
          <KpiTile testid="tmd-kpi-breached" tone="crit" label="SLA Breached" value={k.sla_breached} sub={`${k.critical_breach || 0} critical >150%`} to="/tasks/overdue" />
          <KpiTile testid="tmd-kpi-pre" tone="warn" label="Pre-Breach" value={k.pre_breach} sub="75-100% SLA" to="/tasks?sla=pre_breach" />
          <KpiTile testid="tmd-kpi-esc" tone="crit" label="CFO Escalations" value={k.cfo_escalations} sub="L3-L5 open" to="/tasks?escalation=L3%2B" />
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiTile testid="tmd-kpi-evidence" tone="info" label="Evidence Pending" value={k.evidence_pending} to="/tasks?evidence=pending" />
        <KpiTile testid="tmd-kpi-p1" tone="crit" label="P1 Open" value={k.p1_open} to="/tasks" />
        <KpiTile testid="tmd-kpi-ontrack" tone="good" label="On Track" value={k.on_track} sub="<50% SLA" to="/sla" />
        <KpiTile testid="tmd-kpi-closed" tone="ink" label="Closed" value={k.closed} to="/tasks/closed" />
      </div>

      <Card className="p-5">
        <CardHeader eyebrow="Shortcuts" title="Task views" />
        <div className="p-4 grid grid-cols-2 md:grid-cols-4 gap-2">
          {(data.views || []).map((v) => (
            <Link
              key={v.path}
              to={v.path}
              className="border border-border px-3 py-2.5 hover:border-primary/50 hover:bg-secondary/40 transition-colors"
              data-testid={`tmd-view-${v.label.replace(/\s+/g, "-").toLowerCase()}`}
            >
              <div className="mono text-[10px] uppercase text-muted-foreground">{v.label}</div>
              {v.count != null && <div className="text-lg font-semibold tabular-nums text-ink mt-0.5">{v.count}</div>}
            </Link>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader eyebrow="Concentration" title="Open tasks by department" />
          <div className="overflow-x-auto">
            <table className="tbl w-full">
              <thead>
                <tr>
                  <th className="text-left">Department</th>
                  <th>Open</th>
                  <th>Breached</th>
                  <th>Pre-breach</th>
                  <th>P1</th>
                </tr>
              </thead>
              <tbody>
                {(data.by_department || []).map((d) => (
                  <tr key={d.department}>
                    <td className="text-left font-medium text-sm">{d.department}</td>
                    <td className="tabular-nums">{d.open}</td>
                    <td className={`tabular-nums ${d.breached ? "text-crit font-medium" : ""}`}>{d.breached}</td>
                    <td className={`tabular-nums ${d.pre_breach ? "text-warn" : ""}`}>{d.pre_breach}</td>
                    <td className="tabular-nums">{d.p1}</td>
                  </tr>
                ))}
                {!(data.by_department || []).length && (
                  <tr>
                    <td colSpan={5} className="text-center text-muted-foreground py-6 mono text-xs uppercase">
                      No open tasks
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader eyebrow="Mix" title="Priority & status" />
          <div className="p-4 space-y-5">
            <div>
              <div className="eyebrow mb-2">By priority (open)</div>
              <div className="grid grid-cols-3 gap-2">
                {(data.by_priority || []).map((p) => (
                  <div key={p.priority} className="border border-border p-3">
                    <div className="mono text-[10px] uppercase text-muted-foreground">{p.priority}</div>
                    <div className="text-2xl font-semibold tabular-nums text-ink mt-1">{p.open}</div>
                    <div className="text-[11px] text-muted-foreground mt-1">
                      {p.breached} breached · {p.pre_breach} pre-breach
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="eyebrow mb-2">By status</div>
              <div className="grid grid-cols-3 gap-2">
                {(data.by_status || []).map((s) => (
                  <div key={s.status} className="border border-border p-3">
                    <div className="mono text-[10px] uppercase text-muted-foreground">{s.status}</div>
                    <div className="text-2xl font-semibold tabular-nums text-ink mt-1">{s.count}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader
            eyebrow="Urgent"
            title="SLA breached"
            right={
              <Link to="/tasks/overdue" className="mono text-[10px] uppercase border border-border px-2 py-1">
                View all
              </Link>
            }
          />
          <QueueTable
            rows={queues.overdue}
            emptyHint="No breached open tasks."
            onOpen={(id) => nav(`/tasks/${id}`)}
          />
        </Card>
        <Card>
          <CardHeader
            eyebrow="Watch"
            title="Pre-breach (75-100%)"
            right={
              <Link to="/tasks?sla=pre_breach" className="mono text-[10px] uppercase border border-border px-2 py-1">
                View all
              </Link>
            }
          />
          <QueueTable
            rows={queues.pre_breach}
            emptyHint="No tasks in the pre-breach window."
            onOpen={(id) => nav(`/tasks/${id}`)}
          />
        </Card>
        <Card>
          <CardHeader
            eyebrow="CFO attention"
            title="L3-L5 escalations"
            right={
              <Link to="/escalation" className="mono text-[10px] uppercase border border-border px-2 py-1">
                Escalation center
              </Link>
            }
          />
          <QueueTable
            rows={queues.escalations}
            emptyHint="No CFO-level escalations open."
            onOpen={(id) => nav(`/tasks/${id}`)}
          />
        </Card>
        <Card>
          <CardHeader
            eyebrow="Blockers"
            title="Evidence pending"
            right={
              <Link to="/tasks?evidence=pending" className="mono text-[10px] uppercase border border-border px-2 py-1">
                View all
              </Link>
            }
          />
          <QueueTable
            rows={queues.evidence_pending}
            emptyHint="All open tasks have evidence uploaded."
            onOpen={(id) => nav(`/tasks/${id}`)}
          />
        </Card>
      </div>
    </div>
  );
}
