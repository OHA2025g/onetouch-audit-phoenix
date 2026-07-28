import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, SeverityBadge, RiskBadge, SLAIndicator } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { Bot } from "lucide-react";
import { toast } from "sonner";

export default function EscalationCenter() {
  const [items, setItems] = useState(null);
  const [pack, setPack] = useState(null);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  useEffect(() => {
    api.get("/tasks?limit=600").then((r) =>
      setItems(r.data.items.filter((t) => t.escalation_level !== "L0" && t.status !== "Closed")),
    );
  }, []);

  const runRemediation = async () => {
    setBusy(true);
    try {
      const r = await api.post("/agents/run", {
        agent: "remediation",
        goal: "Remediation pack for escalated / high-impact work",
        params: { top_n: 5 },
      });
      setPack(r.data.run);
      toast.success("Remediation pack ready - review in Agent Workbench to approve");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Agent failed");
    } finally {
      setBusy(false);
    }
  };

  if (!items) return <Loading />;
  return (
    <div data-testid="escalation-center" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Action Command Center"
        title="Escalation Center"
        right={
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={runRemediation}
              className="mono text-[10px] uppercase border border-border px-2.5 py-1.5 hover:border-primary inline-flex items-center gap-1"
              data-testid="escalation-remediation-agent"
            >
              <Bot size={11} /> {busy ? "Running…" : "Agent pack"}
            </button>
            <span className="mono text-[11px] uppercase text-muted-foreground">{items.length} escalated</span>
          </div>
        }
      />

      {pack && (
        <Card className="p-5 space-y-2">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="eyebrow">Remediation Orchestrator</div>
              <div className="text-sm font-medium">{pack.brief}</div>
            </div>
            <Link to={`/agents?agent=remediation`} className="mono text-[10px] uppercase text-primary">
              Open workbench →
            </Link>
          </div>
          <ul className="list-disc pl-4 text-sm text-foreground/80 space-y-1">
            {(pack.insights || []).slice(0, 5).map((i) => (
              <li key={i}>{i}</li>
            ))}
          </ul>
          <div className="mono text-[10px] text-muted-foreground">
            {(pack.proposed_actions || []).filter((a) => a.status === "pending").length} actions awaiting approval · {pack.id}
          </div>
        </Card>
      )}

      <Card className="p-5">
        <DataTable
          testidPrefix="esc"
          rows={items}
          searchKeys={["id", "party", "title"]}
          filters={[
            { key: "escalation_level", label: "Level", options: ["L1", "L2", "L3", "L4", "L5"].map((l) => ({ value: l, label: l })) },
          ]}
          onRowClick={(r) => nav(`/tasks/${r.id}`)}
          columns={[
            { key: "id", label: "Task", render: (r) => <span className="mono text-[11px] font-medium">{r.id}</span> },
            { key: "party", label: "Party" },
            { key: "department", label: "Dept", render: (r) => <span className="mono text-[10px] uppercase">{r.department}</span> },
            { key: "severity", label: "Sev", render: (r) => <SeverityBadge sev={r.severity} /> },
            {
              key: "escalation_level",
              label: "Level",
              render: (r) => <span className="mono text-[11px] px-2 py-0.5 bg-red-50 text-crit uppercase">{r.escalation_level}</span>,
            },
            { key: "sla_consumed_pct", label: "SLA", render: (r) => <SLAIndicator pct={r.sla_consumed_pct} />, sortable: true },
          ]}
          initialSort={{ key: "sla_consumed_pct", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
