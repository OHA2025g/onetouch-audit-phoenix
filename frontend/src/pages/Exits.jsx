import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader } from "@/components/Atoms";
import { RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

const CHECK_KEYS = [
  ["deposit_adjust", "Deposit adjust"],
  ["damages_assessed", "Damages assessed"],
  ["approvals_complete", "Approvals complete"],
  ["no_dues_certificate", "No-dues certificate"],
];

export default function Exits() {
  const [status, setStatus] = useState("open");
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState(null);

  const load = () => {
    const params = { limit: 200 };
    if (status) params.status = status;
    api.get("/exits", { params }).then((r) => {
      setItems(r.data.items || []);
      setCounts(r.data.counts || {});
    }).catch(() => { setItems([]); setCounts({}); });
  };

  useEffect(() => {
    load();
  }, [status]);

  const promote = async () => {
    setBusy(true);
    try {
      const r = await api.post("/exits/promote", null, { params: { limit: 40 } });
      toast.success(`Promoted ${r.data.total} exit cases`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Promote failed");
    } finally {
      setBusy(false);
    }
  };

  const openDetail = async (id) => {
    try {
      const r = await api.get(`/exits/${id}`);
      setDetail(r.data);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Load failed");
    }
  };

  const toggleCheck = async (key, value) => {
    if (!detail?.exit) return;
    try {
      const r = await api.patch(`/exits/${detail.exit.id}/checklist`, { [key]: value });
      setDetail(r.data);
      load();
      toast.success("Checklist updated");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Update failed");
    }
  };

  const closeCase = async () => {
    if (!detail?.exit) return;
    try {
      const r = await api.post(`/exits/${detail.exit.id}/close`);
      setDetail({ exit: r.data.exit, checklist_complete: true });
      toast.success("Exit closed");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Close blocked");
    }
  };

  const snap = detail?.exit?.dues_snapshot;

  return (
    <div data-testid="exits-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 3 · Specialised resolution"
        title="Exit / F&F cases"
        right={
          <div className="flex gap-2">
            <Link to="/fnf" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Keyword view
            </Link>
            <Link to="/agents?agent=exit_fnf&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={promote}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Promoting…" : "Promote from keywords"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Each exit freezes a dues snapshot at open. Close is gated on checklist completion - snapshot is never rewritten.
      </p>

      <div className="flex flex-wrap gap-2 items-center">
        {["", "open", "closed"].map((s) => (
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

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="overflow-hidden">
          <table className="tbl w-full">
            <thead>
              <tr>
                <th>ID</th>
                <th>Party</th>
                <th>Snap NAP</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((e) => (
                <tr key={e.id} className={detail?.exit?.id === e.id ? "bg-primary/5" : "cursor-pointer"} onClick={() => openDetail(e.id)}>
                  <td className="mono text-xs">{e.id}</td>
                  <td className="font-medium">{e.party}</td>
                  <td className="text-right">{fmtINR(e.dues_snapshot?.net_after_provision)}</td>
                  <td className="mono text-[10px] uppercase">{e.status}</td>
                </tr>
              ))}
              {!items.length && (
                <tr>
                  <td colSpan={4} className="text-sm text-muted-foreground p-4">No exit cases - promote from keyword F&amp;F list.</td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>

        <Card className="p-4">
          {!detail?.exit ? (
            <p className="text-sm text-muted-foreground">Select a case to manage checklist and close gate.</p>
          ) : (
            <div className="space-y-4">
              <div>
                <div className="font-medium">{detail.exit.party}</div>
                <div className="mono text-[10px] uppercase text-muted-foreground">{detail.exit.id} · {detail.exit.status}</div>
              </div>
              {snap && (
                <div className="text-xs space-y-1 border border-border p-3 bg-secondary/60">
                  <div className="mono text-[10px] uppercase text-muted-foreground">Frozen dues snapshot</div>
                  <div>Net OS {fmtINR(snap.net_os)} · SD {fmtINR(snap.security_deposit)} · NAP {fmtINR(snap.net_after_provision)}</div>
                  <div className="text-muted-foreground">at {snap.snapshot_at}</div>
                </div>
              )}
              <div className="space-y-2">
                {CHECK_KEYS.map(([key, label]) => (
                  <label key={key} className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      disabled={detail.exit.status === "closed"}
                      checked={!!detail.exit.checklist?.[key]}
                      onChange={(ev) => toggleCheck(key, ev.target.checked)}
                    />
                    {label}
                  </label>
                ))}
              </div>
              <button
                type="button"
                disabled={detail.exit.status === "closed" || !detail.checklist_complete}
                onClick={closeCase}
                className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 disabled:opacity-40"
              >
                Close case
              </button>
              {!detail.checklist_complete && detail.exit.status !== "closed" && (
                <p className="text-xs text-warn">Checklist incomplete - close blocked.</p>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
