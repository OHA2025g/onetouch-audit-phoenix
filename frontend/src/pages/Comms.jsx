import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader, EmptyState } from "@/components/Atoms";
import { Sparkles, Send, CheckCircle2 } from "lucide-react";
import { toast } from "sonner";

export default function Comms() {
  const [templates, setTemplates] = useState([]);
  const [items, setItems] = useState([]);
  const [status, setStatus] = useState("draft");
  const [templateKey, setTemplateKey] = useState("reminder_soft");
  const [taskId, setTaskId] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.get("/comms/templates").then((r) => setTemplates(r.data.templates || []));
    const params = { limit: 100 };
    if (status) params.status = status;
    api.get("/comms", { params }).then((r) => setItems(r.data.items || []));
  };

  useEffect(() => {
    load();
  }, [status]);

  const draft = async () => {
    if (!taskId.trim()) return toast.error("Task ID required");
    setBusy(true);
    try {
      const r = await api.post("/comms/draft", { template_key: templateKey, task_id: taskId.trim() });
      toast.success(`Draft ${r.data.communication?.id}`);
      setStatus("draft");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Draft failed");
    } finally {
      setBusy(false);
    }
  };

  const approve = async (id) => {
    try {
      await api.post(`/comms/${id}/approve`);
      toast.success("Approved");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve failed");
    }
  };

  const deliver = async (id) => {
    try {
      await api.post(`/comms/${id}/deliver`);
      toast.success("Delivered as comment + notify");
      setStatus("delivered");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Deliver failed");
    }
  };

  const reject = async (id) => {
    try {
      await api.post(`/comms/${id}/reject`, { note: "Rejected from Comms UI" });
      toast.message("Rejected - no outbound delivery");
      setStatus("rejected");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Reject failed");
    }
  };

  return (
    <div data-testid="comms-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 2 · Comms & dunning"
        title="Collections communications"
        right={
          <Link to="/agents?agent=dunning&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2 inline-flex items-center gap-1">
            <Sparkles size={12} /> Agent
          </Link>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Draft from templates → approve → deliver as an in-app task comment and notification.
        External email send is not enabled yet (HITL path only).
      </p>

      <Card className="p-4 space-y-3">
        <div className="mono text-[10px] uppercase text-muted-foreground">New draft</div>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
          <select
            value={templateKey}
            onChange={(e) => setTemplateKey(e.target.value)}
            className="border border-border px-2 py-1.5 text-sm"
          >
            {templates.map((t) => (
              <option key={t.id} value={t.key}>{t.key}</option>
            ))}
          </select>
          <input
            value={taskId}
            onChange={(e) => setTaskId(e.target.value)}
            placeholder="Task ID e.g. TSK-00012"
            className="border border-border px-2 py-1.5 text-sm col-span-2"
            data-testid="comms-task-id"
          />
          <button
            type="button"
            disabled={busy}
            onClick={draft}
            className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2"
          >
            {busy ? "Drafting…" : "Draft"}
          </button>
        </div>
      </Card>

      <div className="flex gap-2 flex-wrap">
        {["draft", "approved", "rejected", "delivered", "queued_email", ""].map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => setStatus(s)}
            className={`mono text-[10px] uppercase px-3 py-1.5 border ${status === s ? "border-primary bg-primary/5" : "border-border"}`}
          >
            {s || "all"}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {items.length === 0 ? (
          <EmptyState
            title="No communications"
            hint="Draft a dunning or reminder from an open task, or use the compose form above."
            to="/tasks/my"
            actionLabel="Open My Tasks →"
            className="py-10"
          />
        ) : (
          items.map((c) => (
            <Card key={c.id} className="p-4 space-y-2" data-testid={`comm-${c.id}`}>
              <div className="flex items-start justify-between gap-3 flex-wrap">
                <div>
                  <div className="mono text-[10px] uppercase text-muted-foreground">{c.id} · {c.template_key} · {c.status}</div>
                  <div className="font-medium text-sm mt-1">{c.subject}</div>
                  <div className="text-xs text-muted-foreground mt-0.5">{c.party} · <Link className="text-primary" to={`/tasks/${c.task_id}`}>{c.task_id}</Link></div>
                </div>
                <div className="flex gap-2">
                  {c.status === "draft" && (
                    <>
                      <button type="button" onClick={() => approve(c.id)} className="mono text-[10px] uppercase border border-border px-2 py-1.5 inline-flex items-center gap-1">
                        <CheckCircle2 size={11} /> Approve
                      </button>
                      <button type="button" onClick={() => reject(c.id)} className="mono text-[10px] uppercase border border-red-300 text-crit px-2 py-1.5">
                        Reject
                      </button>
                    </>
                  )}
                  {(c.status === "draft" || c.status === "approved") && (
                    <button type="button" onClick={() => deliver(c.id)} className="mono text-[10px] uppercase bg-primary text-primary-foreground px-2 py-1.5 inline-flex items-center gap-1">
                      <Send size={11} /> Deliver
                    </button>
                  )}
                </div>
              </div>
              <pre className="text-xs text-foreground/80 whitespace-pre-wrap bg-secondary/60 border border-border p-3 max-h-40 overflow-auto">{c.body}</pre>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
