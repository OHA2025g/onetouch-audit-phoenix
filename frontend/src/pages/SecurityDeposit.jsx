import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, EmptyState } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { toast } from "sonner";

export default function SecurityDeposit() {
  const [items, setItems] = useState(null);
  const [over, setOver] = useState([]);
  const [adjustments, setAdjustments] = useState([]);
  const [leaseText, setLeaseText] = useState("");
  const [leasePartyId, setLeasePartyId] = useState("");
  const [leaseResult, setLeaseResult] = useState(null);
  const [error, setError] = useState("");

  const load = () => {
    setError("");
    setItems(null);
    Promise.all([
      api.get("/parties?limit=500"),
      api.get("/sd/review", { params: { limit: 100 } }),
      api.get("/sd/adjustments", { params: { limit: 50 } }),
    ])
      .then(([parties, review, adj]) => {
        setItems(parties.data.items);
        setOver(review.data.items || []);
        setAdjustments(adj.data.items || []);
      })
      .catch(() => setError("Failed to load security deposit data - sign in again if session expired"));
  };

  useEffect(() => {
    load();
  }, []);

  const parseLease = async () => {
    try {
      const r = await api.post("/sd/lease-parse", {
        text: leaseText,
        party_id: leasePartyId || undefined,
      });
      setLeaseResult(r.data);
      toast.success("Lease text parsed (regex - not OCR)");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Parse failed");
    }
  };

  const propose = async (row) => {
    try {
      await api.post("/sd/adjustments", {
        party_id: row.party_id,
        proposed_adjustment: -Math.abs(row.excess || 0),
        rationale: "HITL review: SD exceeds net outstanding - propose reduction (no auto-post)",
      });
      toast.success("SD adjustment proposed - dual SoD approve; never auto-posts");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Propose failed");
    }
  };

  const approve = async (aid) => {
    try {
      const r = await api.post(`/sd/adjustments/${aid}/approve`);
      toast.success(`Adjustment → ${r.data.adjustment?.status}${r.data.adjustment?.post_note ? " (no ERP post)" : ""}`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve blocked (SoD)");
    }
  };

  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading />;
  const filtered = items.filter((p) => (p.security_deposit || 0) > 0 || (p.total || 0) > 5000000);

  return (
    <div data-testid="sd-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Phase 3 · Lease / SD"
        title="Security Deposit Review"
        right={
          <Link to="/agents?agent=lease_sd&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
            Agent
          </Link>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Overcoverage (SD &gt; net OS) candidates for HITL adjustment. Approvals never mutate party SD in OneTouch -
        apply in ERP/ledger outside the product.
      </p>

      <Card className="p-4 space-y-3" data-testid="sd-lease-parse">
        <div className="mono text-[10px] uppercase text-muted-foreground">Lease text assist (regex · not OCR/DMS)</div>
        <p className="text-xs text-muted-foreground">
          Paste lease clauses to extract SD / tenure / forfeiture signals until document store is connected.
        </p>
        <select
          className="border text-sm px-2 py-1.5 w-full max-w-md"
          value={leasePartyId}
          onChange={(e) => setLeasePartyId(e.target.value)}
        >
          <option value="">Optional party context…</option>
          {(over || []).slice(0, 40).map((r) => (
            <option key={r.party_id} value={r.party_id}>{r.party}</option>
          ))}
        </select>
        <textarea
          className="border text-sm p-2 w-full min-h-[88px]"
          placeholder="e.g. Security deposit of ₹5,00,000 refundable… lock-in 36 months… on exit deposit may be adjusted against dues."
          value={leaseText}
          onChange={(e) => setLeaseText(e.target.value)}
        />
        <button type="button" onClick={parseLease} className="mono text-[11px] uppercase border px-3 py-2">
          Parse clauses
        </button>
        {leaseResult && (
          <pre className="text-xs bg-secondary/60 border p-3 overflow-auto max-h-48">
            {JSON.stringify(leaseResult.parse || leaseResult, null, 2)}
          </pre>
        )}
      </Card>

      <Card className="p-4" data-testid="sd-overcoverage">
        <div className="mono text-[10px] uppercase text-muted-foreground mb-3">
          SD &gt; net OS ({over.length})
        </div>
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>Party</th>
              <th>SD</th>
              <th>Net OS</th>
              <th>Excess</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {over.slice(0, 40).map((row) => (
              <tr key={row.party_id}>
                <td>
                  <Link to={`/parties/${row.party_id}`} className="font-medium hover:underline">
                    {row.party}
                  </Link>
                </td>
                <td className="text-right">{fmtINR(row.security_deposit)}</td>
                <td className="text-right">{fmtINR(row.net_os)}</td>
                <td className="text-right text-warn">{fmtINR(row.excess)}</td>
                <td>
                  <button type="button" onClick={() => propose(row)} className="mono text-[10px] uppercase border px-2 py-1">
                    Propose adjust
                  </button>
                </td>
              </tr>
            ))}
            {!over.length && (
              <tr>
                <td colSpan={5} className="text-sm text-muted-foreground p-3">No overcoverage parties in current book.</td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>

      <Card className="p-4">
        <div className="mono text-[10px] uppercase text-muted-foreground mb-3">Adjustment proposals (HITL, no auto-post)</div>
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>ID</th>
              <th>Party</th>
              <th>Proposed</th>
              <th>Status</th>
              <th>Approvals</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {adjustments.map((a) => (
              <tr key={a.id}>
                <td className="mono text-xs">{a.id}</td>
                <td>{a.party}</td>
                <td className="text-right">{fmtINR(a.proposed_adjustment)}</td>
                <td className="mono text-[10px] uppercase">{a.status}</td>
                <td className="text-xs">{(a.approvals || []).map((x) => x.role).join(", ") || "-"}</td>
                <td>
                  {a.status !== "approved" && (
                    <button type="button" onClick={() => approve(a.id)} className="mono text-[10px] uppercase border px-2 py-1">
                      Approve step
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {!adjustments.length && (
              <tr>
                <td colSpan={6} className="p-0">
                  <EmptyState
                    title="No adjustments proposed yet"
                    hint="Pick an overcoverage candidate above and propose an adjustment for SoD approval."
                    className="py-6"
                  />
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>

      <Card className="p-5">
        <div className="mono text-[10px] uppercase text-muted-foreground mb-3">Full SD register</div>
        <DataTable
          testidPrefix="sd"
          rows={filtered.map((p) => ({ ...p, sd_coverage: (p.security_deposit / Math.max(1, p.total)) * 100 }))}
          searchKeys={["party", "entity"]}
          columns={[
            { key: "party", label: "Party", render: (r) => <span className="font-medium">{r.party}</span>, sortable: true },
            { key: "entity", label: "Entity", render: (r) => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "total", label: "Total", align: "right", render: (r) => fmtINR(r.total), sortable: true },
            { key: "security_deposit", label: "SD", align: "right", render: (r) => fmtINR(r.security_deposit), sortable: true },
            {
              key: "sd_coverage",
              label: "SD Coverage %",
              align: "right",
              render: (r) => (
                <span className={r.sd_coverage < 20 ? "text-crit font-medium" : "text-foreground/80"}>
                  {r.sd_coverage.toFixed(1)}%
                </span>
              ),
              sortable: true,
            },
          ]}
          initialSort={{ key: "total", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
