import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader, KpiTile, EmptyState } from "@/components/Atoms";
import { entityName } from "@/lib/entities";
import { toast } from "sonner";
import { RefreshCw, Sparkles, Upload } from "lucide-react";

export default function PaymentRecon() {
  const [status, setStatus] = useState(null);
  const [matches, setMatches] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    try {
      const st = await api.get("/recon/status");
      setStatus(st.data);
      if (st.data?.enabled) {
        const [m, inv] = await Promise.all([
          api.get("/recon/matches", { params: { limit: 80 } }),
          api.get("/recon/invoices", { params: { limit: 40 } }),
        ]);
        setMatches(m.data.items || []);
        setInvoices(inv.data.items || []);
      }
    } catch {
      setStatus({ status: "blocked", detail: "Recon API unavailable", enabled: false });
    }
  };

  useEffect(() => {
    load();
  }, []);

  const runMatch = async () => {
    setBusy(true);
    try {
      const r = await api.post("/recon/run", null, { params: { limit: 80 } });
      toast.success(`Proposed ${r.data.total} matches`);
      await load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Match run failed");
    } finally {
      setBusy(false);
    }
  };

  const decide = async (id, action) => {
    try {
      await api.post(`/recon/matches/${id}/${action}`);
      toast.success(action === "approve" ? "Approved (no ERP post)" : "Rejected");
      await load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Action blocked");
    }
  };

  const counts = status?.counts || {};
  const enabled = !!status?.enabled;

  return (
    <div data-testid="recon-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow={enabled ? "Phase 4 · Demo adapter" : "Blocked · Integration"}
        title="Payment Reconciliation"
        right={
          enabled ? (
            <div className="flex gap-2">
              <Link to="/invoices" className="mono text-[11px] uppercase border px-3 py-2 inline-flex items-center gap-1">
                <Upload size={12} /> Upload invoice
              </Link>
              <button type="button" onClick={load} className="mono text-[11px] uppercase border px-3 py-2 inline-flex items-center gap-1">
                <RefreshCw size={12} /> Refresh
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={runMatch}
                className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
              >
                <Sparkles size={12} /> {busy ? "Matching…" : "Run matching"}
              </button>
            </div>
          ) : null
        }
      />

      <Card className="p-5 space-y-2 max-w-3xl">
        <div className="mono text-[10px] uppercase text-muted-foreground">
          Status · {status?.status || "…"} {status?.source ? `· ${status.source}` : ""}
        </div>
        <p className="text-sm text-foreground/80">{status?.detail}</p>
        {!enabled && (
          <p className="text-sm text-muted-foreground">
            Enable with <span className="mono text-xs">OTA_FF_DOMAIN_RECON=true</span> for demo feed, or connect ERP/bank adapters.
          </p>
        )}
        <Link to="/workflow" className="inline-block mono text-[11px] uppercase border px-3 py-2 mt-1">
          ← Workflow hub
        </Link>
      </Card>

      {enabled && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <KpiTile tone="info" label="Invoices" value={counts.invoices ?? invoices.length} />
            <KpiTile tone="warn" label="Receipts" value={counts.receipts ?? 0} />
            <KpiTile tone="warn" label="Proposed" value={counts.matches_proposed ?? 0} />
            <KpiTile tone="good" label="Approved" value={counts.matches_approved ?? 0} />
          </div>

          <Card className="overflow-hidden" data-testid="recon-matches">
            <div className="mono text-[10px] uppercase text-muted-foreground p-3 border-b">Matches (HITL · never auto-posts)</div>
            <table className="tbl w-full">
              <thead>
                <tr>
                  <th>Party</th>
                  <th>Kind</th>
                  <th>Matched</th>
                  <th>Conf</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {matches.length === 0 && (
                  <tr>
                    <td colSpan={6} className="p-0">
                      <EmptyState
                        title="No matches yet"
                        hint="Run matching against uploaded invoices and bank lines. Approvals never auto-post."
                        actionLabel="Run matching"
                        action={runMatch}
                        className="py-8"
                      />
                    </td>
                  </tr>
                )}
                {matches.slice(0, 40).map((m) => (
                  <tr key={m.id}>
                    <td>
                      <div className="font-medium">{m.party}</div>
                      <div className="text-xs text-muted-foreground">{entityName(m)}</div>
                    </td>
                    <td className="mono text-xs">{m.match_kind}</td>
                    <td className="tabular-nums">{fmtINR(m.matched_amount)}</td>
                    <td className="mono text-xs">{m.confidence}</td>
                    <td className="mono text-xs">{m.status}{m.posted === false && m.status === "approved" ? " · unposted" : ""}</td>
                    <td className="text-right space-x-1">
                      {m.status === "proposed" && (
                        <>
                          <button type="button" className="mono text-[10px] uppercase border px-2 py-1" onClick={() => decide(m.id, "approve")}>
                            Approve
                          </button>
                          <button type="button" className="mono text-[10px] uppercase border px-2 py-1" onClick={() => decide(m.id, "reject")}>
                            Reject
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
