import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, StatusPill } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { Bot, CheckCircle2, XCircle } from "lucide-react";
import { toast } from "sonner";

export default function ApprovalQueue() {
  const [items, setItems] = useState(null);
  const [agentItems, setAgentItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const nav = useNavigate();

  const load = () => {
    api.get("/tasks?status=In Review&limit=400").then((r) => setItems(r.data.items));
    api.get("/agents/approvals").then((r) => setAgentItems(r.data.items || []));
  };

  useEffect(() => {
    load();
  }, []);

  const approveOne = async (runId, actionId) => {
    setBusy(true);
    try {
      await api.post(`/agents/runs/${runId}/approve`, { action_ids: [actionId] });
      toast.success("Action approved");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve failed");
    } finally {
      setBusy(false);
    }
  };

  const rejectOne = async (runId, actionId) => {
    setBusy(true);
    try {
      await api.post(`/agents/runs/${runId}/reject`, { action_ids: [actionId], reason: "Rejected from approval queue" });
      toast.message("Action rejected");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Reject failed");
    } finally {
      setBusy(false);
    }
  };

  if (!items) return <Loading />;
  return (
    <div data-testid="approval-queue" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Action Command Center"
        title="Approval Queue"
        right={
          <span className="mono text-[11px] uppercase text-slate-500">
            {items.length} tasks · {agentItems.length} agent actions
          </span>
        }
      />

      {agentItems.length > 0 && (
        <Card className="p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <div className="eyebrow flex items-center gap-1"><Bot size={11} /> Agent HITL</div>
              <div className="font-medium text-sm">Proposed agent actions</div>
            </div>
            <Link to="/agents" className="mono text-[10px] uppercase text-blue-700">Workbench →</Link>
          </div>
          <div className="space-y-2">
            {agentItems.map((a) => (
              <div key={`${a.run_id}-${a.id}`} className="border border-slate-200 px-3 py-2 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="text-sm font-medium">{a.title}</div>
                  <div className="mono text-[10px] text-slate-500">{a.agent} · {a.run_id} · {a.tool}</div>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => approveOne(a.run_id, a.id)}
                    className="mono text-[10px] uppercase bg-emerald-700 text-white px-2 py-1 inline-flex items-center gap-1"
                  >
                    <CheckCircle2 size={10} /> Approve
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => rejectOne(a.run_id, a.id)}
                    className="mono text-[10px] uppercase border border-slate-300 px-2 py-1 inline-flex items-center gap-1"
                  >
                    <XCircle size={10} /> Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="p-5">
        <DataTable
          testidPrefix="approvals"
          rows={items}
          searchKeys={["id", "party", "title"]}
          onRowClick={(r) => nav(`/tasks/${r.id}`)}
          columns={[
            { key: "id", label: "Task", render: (r) => <span className="mono text-[11px] font-medium">{r.id}</span> },
            { key: "title", label: "Title", render: (r) => <span className="text-xs">{r.title}</span> },
            { key: "party", label: "Party" },
            { key: "department", label: "Dept", render: (r) => <span className="mono text-[10px] uppercase">{r.department}</span> },
            {
              key: "evidence_sufficiency_score",
              label: "Evidence Score",
              align: "right",
              render: (r) => (
                <span className={r.evidence_sufficiency_score >= 70 ? "text-emerald-700" : "text-amber-700"}>
                  {r.evidence_sufficiency_score}/100
                </span>
              ),
              sortable: true,
            },
            { key: "status", label: "Status", render: (r) => <StatusPill status={r.status} /> },
          ]}
        />
      </Card>
    </div>
  );
}
