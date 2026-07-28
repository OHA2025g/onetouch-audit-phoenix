import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader, EmptyState } from "@/components/Atoms";
import { RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function Disputes() {
  const [status, setStatus] = useState("");
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [waivers, setWaivers] = useState([]);
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState(null);

  const load = () => {
    const params = { limit: 200 };
    if (status) params.status = status;
    api.get("/disputes", { params }).then((r) => {
      setItems(r.data.items || []);
      setCounts(r.data.counts || {});
    }).catch(() => { setItems([]); setCounts({}); });
    api.get("/waivers", { params: { limit: 100 } }).then((r) => setWaivers(r.data.items || [])).catch(() => setWaivers([]));
  };

  useEffect(() => {
    load();
  }, [status]);

  const promote = async () => {
    setBusy(true);
    try {
      const r = await api.post("/disputes/promote", null, { params: { limit: 40 } });
      toast.success(`Promoted ${r.data.total} dispute cases`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Promote failed");
    } finally {
      setBusy(false);
    }
  };

  const openDraft = async (id) => {
    try {
      await api.patch(`/disputes/${id}`, { status: "open" });
      toast.success("Dispute opened");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Update failed");
    }
  };

  const proposeWaiver = async (disputeId) => {
    try {
      await api.post(`/disputes/${disputeId}/waivers`, { requested_pct: 0.5, note: "HITL waiver scenario 50%" });
      toast.success("Waiver proposed - dual SoD required");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Waiver failed");
    }
  };

  const approveWaiver = async (wid) => {
    try {
      const r = await api.post(`/waivers/${wid}/approve`);
      toast.success(`Waiver → ${r.data.waiver?.status}`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve blocked (SoD)");
    }
  };

  return (
    <div data-testid="disputes-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 3 · Specialised resolution"
        title="Disputes & Waivers"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=dispute_waiver&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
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
        Structured dispute cases replace keyword-only remarks. Waivers require distinct dual-role approval -
        maker cannot self-approve; never auto-posts write-offs.
      </p>

      <div className="flex flex-wrap gap-2 items-center">
        {["", "draft", "open", "resolved"].map((s) => (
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

      <Card className="overflow-hidden">
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>ID</th>
              <th>Party</th>
              <th>Category</th>
              <th>Disputed</th>
              <th>Undisputed</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.id} className={selected?.id === d.id ? "bg-primary/5" : ""}>
                <td className="mono text-xs">{d.id}</td>
                <td>
                  <button type="button" className="text-left font-medium hover:underline" onClick={() => setSelected(d)}>
                    {d.party}
                  </button>
                </td>
                <td className="text-xs">{d.category}</td>
                <td className="text-right">{fmtINR(d.disputed_amt)}</td>
                <td className="text-right">{fmtINR(d.undisputed_amt)}</td>
                <td className="mono text-[10px] uppercase">{d.status}</td>
                <td className="space-x-1">
                  {d.status === "draft" && (
                    <button type="button" onClick={() => openDraft(d.id)} className="mono text-[10px] uppercase border px-2 py-1">
                      Open
                    </button>
                  )}
                  {(d.status === "open" || d.status === "draft") && (
                    <button type="button" onClick={() => proposeWaiver(d.id)} className="mono text-[10px] uppercase border px-2 py-1">
                      Propose waiver
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {!items.length && (
              <tr>
                <td colSpan={7} className="p-0">
                  <EmptyState
                    title="No cases yet"
                    hint="Promote disputes from IA keyword remarks, or open an ageing task with a dispute flag."
                    actionLabel="Promote from IA"
                    action={promote}
                    className="py-8"
                  />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>

      <Card className="p-4">
        <div className="mono text-[10px] uppercase text-muted-foreground mb-3">Waivers (SoD dual approval)</div>
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>ID</th>
              <th>Party</th>
              <th>Amount</th>
              <th>Status</th>
              <th>Approvals</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {waivers.map((w) => (
              <tr key={w.id}>
                <td className="mono text-xs">{w.id}</td>
                <td>{w.party}</td>
                <td className="text-right">{fmtINR(w.requested_amt)}</td>
                <td className="mono text-[10px] uppercase">{w.status}</td>
                <td className="text-xs">{(w.approvals || []).map((a) => a.role).join(", ") || "-"}</td>
                <td>
                  {w.status !== "approved" && (
                    <button type="button" onClick={() => approveWaiver(w.id)} className="mono text-[10px] uppercase border px-2 py-1">
                      Approve step
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {!waivers.length && (
              <tr>
                <td colSpan={6} className="p-0">
                  <EmptyState
                    title="No waivers yet"
                    hint="Open a dispute case and propose a waiver for SoD dual approval."
                    className="py-6"
                  />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
