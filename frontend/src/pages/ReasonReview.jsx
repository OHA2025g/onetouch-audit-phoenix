import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader } from "@/components/Atoms";
import { CheckCircle2, XCircle, RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

const CODES = [
  "collection", "reconciliation", "dispute", "leasing", "waiver",
  "litigation", "exit", "fnf", "accounting_adjustment", "unknown",
];

export default function ReasonReview() {
  const [status, setStatus] = useState("needs_review");
  const [items, setItems] = useState([]);
  const [counts, setCounts] = useState({});
  const [busy, setBusy] = useState(false);
  const [edits, setEdits] = useState({});

  const load = () => {
    api.get("/reasons", { params: { status, limit: 150 } }).then((r) => {
      setItems(r.data.items || []);
      setCounts(r.data.all_counts || {});
    });
  };

  useEffect(() => {
    load();
  }, [status]);

  const classify = async () => {
    setBusy(true);
    try {
      const r = await api.post("/reasons/classify", { limit: 40, missing_only: true });
      toast.success(`Classified ${r.data.total} parties (${r.data.counts?.proposed || 0} high-confidence)`);
      // Show both buckets after batch
      setStatus("needs_review");
      load();
      // also refresh proposed count via second fetch in all_counts
    } catch (e) {
      toast.error(e.response?.data?.detail || "Classify failed");
    } finally {
      setBusy(false);
    }
  };

  const setEdit = (id, patch) => {
    setEdits((prev) => ({ ...prev, [id]: { ...(prev[id] || {}), ...patch } }));
  };

  const accept = async (rec) => {
    const e = edits[rec.id] || {};
    try {
      await api.post(`/reasons/${rec.id}/accept`, {
        edited_code: e.code || rec.code,
        edited_reason: e.reason || rec.proposed_reason,
        apply_to_party: true,
        note: "Accepted from Reason Review",
      });
      toast.success(`Accepted · ${rec.party}`);
      load();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Accept failed");
    }
  };

  const reject = async (rec) => {
    try {
      await api.post(`/reasons/${rec.id}/reject`, { note: "Rejected from Reason Review" });
      toast.message(`Rejected · ${rec.party}`);
      load();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Reject failed");
    }
  };

  return (
    <div data-testid="reason-review" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Evidence · Reason intelligence"
        title="Reason review queue"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=reason_intelligence&section=evidence" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={classify}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Classifying…" : "Classify batch"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Review structured reason codes proposed from IA remarks / outstanding reasons. Accept writes the
        reason onto the party register with an audit trail. Low-confidence items stay in Needs review.
      </p>

      <div className="flex flex-wrap gap-2 items-center">
        {[
          { id: "needs_review", label: `Needs review (${counts.needs_review || 0})` },
          { id: "proposed", label: `Proposed (${counts.proposed || 0})` },
          { id: "accepted", label: `Accepted (${counts.accepted || 0})` },
          { id: "rejected", label: `Rejected (${counts.rejected || 0})` },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setStatus(t.id)}
            className={`mono text-[10px] uppercase px-2.5 py-1 border ${
              status === t.id ? "border-primary bg-secondary/60" : "border-border"
            }`}
          >
            {t.label}
          </button>
        ))}
        <button type="button" onClick={load} className="mono text-[10px] uppercase text-muted-foreground inline-flex items-center gap-1 ml-auto">
          <RefreshCw size={11} /> Refresh
        </button>
      </div>

      <Card className="overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-secondary/60 mono text-[10px] uppercase text-muted-foreground">
            <tr>
              <th className="text-left px-3 py-2">Party</th>
              <th className="text-left px-3 py-2">Confidence</th>
              <th className="text-left px-3 py-2">Code</th>
              <th className="text-left px-3 py-2">Proposed reason</th>
              <th className="text-left px-3 py-2">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((rec) => {
              const e = edits[rec.id] || {};
              const decidable = rec.status === "needs_review" || rec.status === "proposed";
              return (
                <tr key={rec.id} data-testid={`reason-row-${rec.id}`}>
                  <td className="px-3 py-2 align-top">
                    <Link to={`/parties/${rec.party_id}`} className="text-primary hover:underline font-medium">
                      {rec.party}
                    </Link>
                    <div className="mono text-[9px] text-muted-foreground">{rec.entity}</div>
                    {rec.source_reason && (
                      <div className="text-[11px] text-muted-foreground mt-1 max-w-xs truncate" title={rec.source_reason}>
                        Was: {rec.source_reason}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2 align-top mono text-[11px]">
                    {Math.round((rec.confidence || 0) * 100)}%
                    <div className="text-[9px] uppercase text-muted-foreground">{rec.status}</div>
                  </td>
                  <td className="px-3 py-2 align-top">
                    {decidable ? (
                      <select
                        className="border border-border text-xs p-1 w-full max-w-[140px]"
                        value={e.code || rec.code}
                        onChange={(ev) => setEdit(rec.id, { code: ev.target.value })}
                      >
                        {CODES.map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    ) : (
                      <span className="mono text-[11px]">{rec.code}</span>
                    )}
                  </td>
                  <td className="px-3 py-2 align-top">
                    {decidable ? (
                      <textarea
                        className="border border-border text-xs p-1.5 w-full min-h-[56px]"
                        value={e.reason != null ? e.reason : rec.proposed_reason}
                        onChange={(ev) => setEdit(rec.id, { reason: ev.target.value })}
                      />
                    ) : (
                      <span className="text-xs text-foreground/80">{rec.proposed_reason}</span>
                    )}
                  </td>
                  <td className="px-3 py-2 align-top whitespace-nowrap">
                    {decidable ? (
                      <div className="flex flex-col gap-1">
                        <button
                          type="button"
                          onClick={() => accept(rec)}
                          className="mono text-[9px] uppercase bg-emerald-700 text-white px-2 py-1 inline-flex items-center gap-1"
                        >
                          <CheckCircle2 size={10} /> Accept
                        </button>
                        <button
                          type="button"
                          onClick={() => reject(rec)}
                          className="mono text-[9px] uppercase border border-border px-2 py-1 inline-flex items-center gap-1"
                        >
                          <XCircle size={10} /> Reject
                        </button>
                      </div>
                    ) : (
                      <span className="mono text-[9px] uppercase text-muted-foreground">
                        {rec.reviewed_by || "-"}
                      </span>
                    )}
                  </td>
                </tr>
              );
            })}
            {!items.length && (
              <tr>
                <td colSpan={5} className="px-3 py-10 text-center text-muted-foreground text-sm">
                  No items in this queue. Run Classify batch or the Reason Intelligence agent.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
