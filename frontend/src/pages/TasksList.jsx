import React, { useEffect, useState, useMemo } from "react";
import { api } from "@/lib/api";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Card, SeverityBadge, StatusPill, SLAIndicator, PageHeader } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { useAuth } from "@/lib/auth";

const SCOPE_LABEL = {
  my: "My Tasks",
  "assigned-by-me": "Assigned by Me",
  department: "Department Tasks",
  team: "Team Tasks",
  overdue: "Overdue Tasks",
  closed: "Closed Tasks",
  all: "All Tasks",
};

export default function TasksList({ scope }) {
  const [items, setItems] = useState(null);
  const { user } = useAuth();
  const nav = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const params = { limit: 600 };
    if (scope === "overdue") params.sla = "overdue";
    if (scope === "closed") params.status = "Closed";
    // URL query overrides for deep-link filters from KPI related links
    if (searchParams.get("sla")) params.sla = searchParams.get("sla");
    if (searchParams.get("escalation")) params.escalation = searchParams.get("escalation");
    if (searchParams.get("evidence")) params.evidence = searchParams.get("evidence");
    if (searchParams.get("status")) params.status = searchParams.get("status");
    api.get("/tasks", { params }).then(r => setItems(r.data.items));
  }, [scope, searchParams]);

  const filtered = useMemo(() => {
    if (!items || !user) return items;
    if (scope === "my") return items.filter(t => t.current_owner === user.id);
    if (scope === "assigned-by-me") return items.filter(t => t.department_head === user.id || t.team_lead === user.id);
    if (scope === "department") return items.filter(t => t.department === user.department);
    if (scope === "team") return items.filter(t => t.team_lead === user.id || t.department === user.department);
    return items;
  }, [items, scope, user]);

  if (!filtered) return <Loading/>;

  const filterHint = [
    searchParams.get("sla") && `SLA=${searchParams.get("sla")}`,
    searchParams.get("escalation") && `Esc=${searchParams.get("escalation")}`,
    searchParams.get("evidence") && `Evidence=${searchParams.get("evidence")}`,
  ].filter(Boolean).join(" · ");

  return (
    <div data-testid={`tasks-list-${scope}`} className="space-y-6 fade-up">
      <PageHeader
        eyebrow="Action Command Center"
        title={SCOPE_LABEL[scope] || "Tasks"}
        subtitle={`${filtered.length} tasks${filterHint ? ` · ${filterHint}` : ""} · click a row to open`}
      />
      <Card className="p-5">
        <DataTable testidPrefix={`tasks-${scope}`} rows={filtered} searchKeys={["id","title","party"]}
          emptyMessage="No tasks in this view. Open Workflow Automation to run controls or check All Tasks."
          filters={[
            { key: "priority", label: "Priority", options: ["P1","P2","P3"].map(p => ({ value: p, label: p })) },
            { key: "status", label: "Status", options: ["Open","In Review","Closed"].map(s => ({ value: s, label: s })) },
            { key: "department", label: "Dept", options: [...new Set((items || []).map(i => i.department))].map(d => ({ value: d, label: d })) },
          ]}
          onRowClick={r => nav(`/tasks/${r.id}`)}
          columns={[
            { key: "id", label: "ID", render: r => <span className="mono text-[11px] font-medium text-primary">{r.id}</span> },
            { key: "title", label: "Title", render: r => <span className="text-xs text-left block text-ink">{r.title}</span>, headerAlign: "left", align: "left" },
            { key: "party", label: "Party", render: r => <span className="text-xs font-medium text-ink">{r.party}</span> },
            { key: "department", label: "Dept", render: r => <span className="mono text-[10px] uppercase text-muted-foreground">{r.department}</span> },
            { key: "priority", label: "Pri", render: r => (
              <span className={`mono text-[10px] uppercase font-medium ${r.priority === "P1" ? "text-crit" : r.priority === "P2" ? "text-warn" : "text-muted-foreground"}`}>{r.priority}</span>
            ) },
            { key: "severity", label: "Sev", render: r => <SeverityBadge sev={r.severity}/> },
            { key: "status", label: "Status", render: r => <StatusPill status={r.status}/> },
            { key: "sla_consumed_pct", label: "SLA", render: r => <SLAIndicator pct={r.sla_consumed_pct} escalation={r.escalation_level}/>, sortable: true },
          ]}
          initialSort={{ key: "sla_consumed_pct", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
