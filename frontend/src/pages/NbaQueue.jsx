import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader, EmptyState } from "@/components/Atoms";
import { Sparkles, Play } from "lucide-react";
import { toast } from "sonner";

export default function NbaQueue() {
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("proposed");
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.get("/nba", { params: { status, limit: 80 } }).then((r) => setItems(r.data.items || []));
  };

  useEffect(() => {
    load();
  }, [status]);

  const recommend = async () => {
    setBusy(true);
    try {
      const r = await api.post("/nba/recommend", { limit: 15 });
      toast.success(`Recommended ${r.data.total} actions`);
      setStatus("proposed");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Recommend failed");
    } finally {
      setBusy(false);
    }
  };

  const execute = async (id) => {
    try {
      await api.post(`/nba/${id}/execute`);
      toast.success("NBA executed");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Execute failed");
    }
  };

  return (
    <div data-testid="nba-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 2 · Next-best action"
        title="NBA recommendations"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=nba&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={recommend}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Running…" : "Recommend batch"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Deterministic policy picks action, owner, due date, channel, and template. Execute is HITL -
        posts a comment and may escalate, request evidence, or open a dunning draft.
      </p>

      <div className="flex gap-2">
        {["proposed", "executed"].map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setStatus(s)}
            className={`mono text-[10px] uppercase px-3 py-1.5 border ${status === s ? "border-primary bg-primary/5" : "border-border"}`}
          >
            {s}
          </button>
        ))}
      </div>

      <Card className="overflow-hidden">
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>Action</th>
              <th>Party / Task</th>
              <th>Owner</th>
              <th>Due</th>
              <th>Conf</th>
              <th>Rationale</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="p-0">
                  <EmptyState
                    title="No recommendations yet"
                    hint="Run a recommend batch to propose next-best actions for open tasks."
                    actionLabel="Recommend batch"
                    action={recommend}
                    className="py-8"
                  />
                </td>
              </tr>
            ) : (
              items.map((r) => (
                <tr key={r.id}>
                  <td>
                    <div className="mono text-[10px] uppercase font-medium">{r.action_type}</div>
                    <div className="mono text-[10px] text-muted-foreground">{r.template_key}</div>
                  </td>
                  <td>
                    <div className="text-sm font-medium">{r.party}</div>
                    <Link to={`/tasks/${r.task_id}`} className="mono text-xs text-primary">{r.task_id}</Link>
                  </td>
                  <td className="text-sm">{r.owner_role}</td>
                  <td className="mono text-xs">{r.due_date}</td>
                  <td className="mono text-xs tabular-nums">{Math.round((r.confidence || 0) * 100)}%</td>
                  <td className="text-xs text-muted-foreground max-w-xs">{r.rationale}</td>
                  <td className="text-right">
                    {r.status === "proposed" && (
                      <button
                        type="button"
                        onClick={() => execute(r.id)}
                        className="mono text-[10px] uppercase bg-emerald-600 text-white px-2 py-1.5 inline-flex items-center gap-1"
                      >
                        <Play size={11} /> Execute
                      </button>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
