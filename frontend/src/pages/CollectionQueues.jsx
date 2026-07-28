import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader, EmptyState } from "@/components/Atoms";
import { Play } from "lucide-react";
import { toast } from "sonner";

function fmt(n) {
  if (n == null) return "-";
  return `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
}

export default function CollectionQueues() {
  const [queue, setQueue] = useState(null);
  const [horizon, setHorizon] = useState("daily");
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.get("/collections/queues/latest", { params: { horizon } }).then((r) => setQueue(r.data.queue));
  };

  useEffect(() => {
    load();
  }, [horizon]);

  const build = async () => {
    setBusy(true);
    try {
      const r = await api.post(`/collections/queues/build?horizon=${horizon}&top_n=15`);
      setQueue(r.data.queue);
      toast.success(`${horizon} queue built`);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Build failed");
    } finally {
      setBusy(false);
    }
  };

  const buildViaAgent = async () => {
    setBusy(true);
    try {
      await api.post("/agents/run", {
        agent: "prioritisation",
        goal: `Build ${horizon} top-15 collection queue`,
        params: { horizon, top_n: 15 },
      });
      toast.success("Prioritisation agent run - refresh queue");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Agent failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div data-testid="collection-queues" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Remediation · Phase 1"
        title="Collection priority queues"
        right={
          <div className="flex gap-2">
            <button type="button" disabled={busy} onClick={build} data-testid="cq-build" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Build API
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={buildViaAgent}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Play size={11} /> {busy ? "…" : "Via prioritisation agent"}
            </button>
          </div>
        }
      />

      <div className="flex gap-2">
        {["daily", "weekly"].map((h) => (
          <button
            key={h}
            type="button"
            onClick={() => setHorizon(h)}
            className={`mono text-[10px] uppercase px-2 py-1 border ${horizon === h ? "border-primary bg-secondary/60" : "border-border"}`}
          >
            {h}
          </button>
        ))}
        <Link to="/workflow#remediation" className="mono text-[10px] uppercase text-primary px-2 py-1">
          Workflow Remediation →
        </Link>
      </div>

      <Card className="p-4">
        {!queue ? (
          <EmptyState
            title="No queue yet"
            hint="Build a prioritised recovery queue, or run the prioritisation agent from Workflow."
            actionLabel="Build queue"
            action={build}
            className="py-4"
          />
        ) : (
          <>
            <div className="text-sm mb-3">
              <span className="font-medium">{queue.id}</span>
              <span className="text-muted-foreground text-xs ml-2">{queue.as_of}</span>
              <span className="mono text-[10px] uppercase text-muted-foreground ml-2">{queue.count} items</span>
            </div>
            <table className="w-full text-sm">
              <thead className="mono text-[10px] uppercase text-muted-foreground border-b">
                <tr>
                  <th className="text-left py-2">Rank</th>
                  <th className="text-left py-2">Score</th>
                  <th className="text-left py-2">Party</th>
                  <th className="text-left py-2">SLA %</th>
                  <th className="text-left py-2">Residual</th>
                  <th className="text-left py-2">Task</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {(queue.items || []).map((it) => (
                  <tr key={`${it.rank}-${it.task_id}`}>
                    <td className="py-2 mono text-[11px]">#{it.rank}</td>
                    <td className="py-2 font-medium">{it.score}</td>
                    <td className="py-2">
                      {it.party_id ? (
                        <Link to={`/parties/${it.party_id}`} className="text-primary hover:underline">
                          {it.party}
                        </Link>
                      ) : (
                        it.party
                      )}
                      <div className="mono text-[9px] text-muted-foreground">{it.risk_band} · {it.department}</div>
                    </td>
                    <td className="py-2">{it.sla_consumed_pct}%</td>
                    <td className="py-2">{fmt(it.net_after_provision)}</td>
                    <td className="py-2">
                      <Link to={it.href || `/tasks/${it.task_id}`} className="mono text-[11px] text-primary">
                        {it.task_id}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Card>
    </div>
  );
}
