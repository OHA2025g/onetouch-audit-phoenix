import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader, EmptyState } from "@/components/Atoms";
import { RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function Promises() {
  const [status, setStatus] = useState("");
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [trend, setTrend] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => {
    const params = { limit: 200 };
    if (status) params.status = status;
    api.get("/promises", { params }).then((r) => {
      setItems(r.data.items || []);
      setCounts(r.data.counts || {});
      setTrend(r.data.trend || null);
    });
  };

  useEffect(() => {
    load();
  }, [status]);

  const monitor = async () => {
    setBusy(true);
    try {
      const r = await api.post("/promises/monitor");
      toast.success(`Monitor done · newly broken ${r.data.newly_broken}`);
      setStatus("broken");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Monitor failed");
    } finally {
      setBusy(false);
    }
  };

  const patch = async (id, next) => {
    try {
      if (next === "fulfilled") {
        await api.post(`/promises/${id}/fulfil`, {});
      } else {
        await api.patch(`/promises/${id}`, { status: next });
      }
      toast.success(`PTP → ${next}`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Update failed");
    }
  };

  return (
    <div data-testid="promises-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 2 · Assisted collections"
        title="Promise-to-pay (PTP)"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=ptp_monitor&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={monitor}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Running…" : "Run monitor"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Capture PTPs from Task Detail. Monitor marks past-due open promises as broken - that count feeds
        priority scoring and NBA escalate rules.
      </p>

      <div className="flex flex-wrap gap-2 items-center">
        {["", "open", "broken", "fulfilled", "cancelled"].map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => setStatus(s)}
            className={`mono text-[10px] uppercase px-3 py-1.5 border ${status === s ? "border-primary bg-primary/5" : "border-border"}`}
          >
            {s || "all"} {s ? `(${counts[s] ?? 0})` : ""}
          </button>
        ))}
        <button type="button" onClick={load} className="mono text-[10px] uppercase border border-border px-2 py-1.5 inline-flex items-center gap-1">
          <RefreshCw size={11} /> Refresh
        </button>
      </div>

      {trend?.series && (
        <Card className="p-4" data-testid="ptp-trend">
          <div className="mono text-[10px] uppercase text-muted-foreground mb-2">Broken PTP trend ({trend.days}d) · open {trend.total_open} · broken {trend.total_broken}</div>
          <div className="flex items-end gap-1 h-16">
            {trend.series.map((pt) => (
              <div key={pt.date} className="flex-1 bg-red-100 hover:bg-red-200" style={{ height: `${Math.max(4, (pt.broken || 0) * 12)}px` }} title={`${pt.date}: ${pt.broken}`} />
            ))}
          </div>
        </Card>
      )}

      <Card className="overflow-hidden">
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>ID</th>
              <th>Party</th>
              <th>Date</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Task</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="p-0">
                  <EmptyState
                    title="No promises yet"
                    hint="Capture a promise-to-pay from an open task detail page."
                    to="/tasks/my"
                    actionLabel="Open My Tasks →"
                    className="py-8"
                  />
                </td>
              </tr>
            ) : (
              items.map((p) => (
                <tr key={p.id}>
                  <td className="mono text-xs">{p.id}</td>
                  <td>
                    <div className="font-medium text-sm">{p.party}</div>
                    <div className="mono text-[10px] uppercase text-muted-foreground">{p.entity}</div>
                  </td>
                  <td className="mono text-xs">{p.promised_date}</td>
                  <td className="tabular-nums text-sm">{p.promised_amount != null ? fmtINR(p.promised_amount) : "-"}</td>
                  <td>
                    <span className={`mono text-[10px] uppercase px-2 py-0.5 ${
                      p.status === "broken" ? "bg-red-50 text-crit" :
                      p.status === "fulfilled" ? "bg-emerald-50 text-good" :
                      p.status === "open" ? "bg-amber-50 text-amber-800" : "bg-secondary"
                    }`}>{p.status}</span>
                  </td>
                  <td>
                    {p.task_id ? <Link to={`/tasks/${p.task_id}`} className="mono text-xs text-primary hover:underline">{p.task_id}</Link> : "-"}
                  </td>
                  <td className="text-right space-x-1 whitespace-nowrap">
                    {p.status === "open" && (
                      <>
                        <button type="button" onClick={() => patch(p.id, "fulfilled")} className="mono text-[10px] uppercase border border-emerald-300 text-good px-2 py-1">Fulfill</button>
                        <button type="button" onClick={() => patch(p.id, "broken")} className="mono text-[10px] uppercase border border-red-300 text-crit px-2 py-1">Break</button>
                      </>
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
