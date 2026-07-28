import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function Provision() {
  const [report, setReport] = useState(null);
  const [recs, setRecs] = useState([]);
  const [counts, setCounts] = useState({});
  const [status, setStatus] = useState("proposed");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    setError("");
    setReport(null);
    api.get("/reports/provision").then((r) => setReport(r.data)).catch(() => setError("Failed to load provision report - sign in again if session expired"));
    const params = { limit: 100 };
    if (status) params.status = status;
    api.get("/provisions/recommendations", { params }).then((r) => {
      setRecs(r.data.items || []);
      setCounts(r.data.counts || {});
    }).catch(() => { setRecs([]); setCounts({}); });
  };

  useEffect(() => {
    load();
  }, [status]);

  const recommend = async () => {
    setBusy(true);
    try {
      const r = await api.post("/provisions/recommend", { limit: 40, min_gap: 1000 });
      toast.success(`Generated ${r.data.total} recommendations`);
      setStatus("proposed");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Recommend failed");
    } finally {
      setBusy(false);
    }
  };

  const approve = async (id) => {
    try {
      const r = await api.post(`/provisions/recommendations/${id}/approve`);
      toast.success(`Approved HITL - applied=${r.data.recommendation?.applied}`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve blocked");
    }
  };

  const reject = async (id) => {
    try {
      await api.post(`/provisions/recommendations/${id}/reject`);
      toast.success("Rejected");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Reject failed");
    }
  };

  if (error) return <LoadError message={error} onRetry={load} />;
  if (!report) return <Loading />;

  return (
    <div data-testid="provision-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Phase 4 · Predictive"
        title="Provision Adequacy & Recommendations"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=provision&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={recommend}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Running…" : "Run band engine"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Deterministic ageing-band rates vs actual provision. Finance HITL approve never mutates{" "}
        <span className="mono text-xs">party.provision</span> - apply in ERP outside OneTouch.
      </p>

      <div className="grid grid-cols-3 gap-3">
        <KpiTile tone="info" label="Total Provision" value={fmtINR(report.total_provision)} />
        <KpiTile tone="warn" label="Provision Gap (report)" value={fmtINR(report.total_gap)} />
        <KpiTile tone="crit" label="Proposed recs" value={counts.proposed ?? 0} />
      </div>

      <div className="flex flex-wrap gap-2 items-center">
        {["", "proposed", "approved", "rejected"].map((s) => (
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

      <Card className="overflow-hidden" data-testid="provision-recs">
        <table className="tbl w-full">
          <thead>
            <tr>
              <th>ID</th>
              <th>Party</th>
              <th>Band</th>
              <th>Rec %</th>
              <th>Recommended</th>
              <th>Actual</th>
              <th>Gap</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {recs.map((r) => (
              <tr key={r.id}>
                <td className="mono text-xs">{r.id}</td>
                <td className="font-medium">{r.party}</td>
                <td className="text-xs">{r.band}</td>
                <td className="text-right">{((r.recommended_pct || 0) * 100).toFixed(1)}%</td>
                <td className="text-right">{fmtINR(r.recommended_amt)}</td>
                <td className="text-right">{fmtINR(r.actual_provision)}</td>
                <td className={`text-right ${r.gap > 0 ? "text-crit font-medium" : "text-foreground/80"}`}>{fmtINR(r.gap)}</td>
                <td className="mono text-[10px] uppercase">{r.status}</td>
                <td className="space-x-1 whitespace-nowrap">
                  {r.status === "proposed" && (
                    <>
                      <button type="button" onClick={() => approve(r.id)} className="mono text-[10px] uppercase border px-2 py-1">
                        Approve
                      </button>
                      <button type="button" onClick={() => reject(r.id)} className="mono text-[10px] uppercase border px-2 py-1">
                        Reject
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {!recs.length && (
              <tr>
                <td colSpan={9} className="text-sm text-muted-foreground p-4">
                  No recommendations - run band engine or the Provision agent.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>

      <Card className="p-5">
        <div className="mono text-[10px] uppercase text-muted-foreground mb-3">Traditional gap report (&gt;360 ageing)</div>
        <DataTable
          testidPrefix="prov"
          rows={report.items || report.cases || []}
          searchKeys={["party", "entity"]}
          columns={[
            { key: "party", label: "Party", render: (r) => <span className="font-medium">{r.party}</span>, sortable: true },
            { key: "entity", label: "Entity", render: (r) => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "provision", label: "Provision", align: "right", render: (r) => fmtINR(r.provision), sortable: true },
            { key: "provision_gap", label: "Gap", align: "right", render: (r) => <span className="text-crit font-medium">{fmtINR(r.provision_gap)}</span>, sortable: true },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: (r) => fmtINR(r.net_after_provision) },
          ]}
          initialSort={{ key: "provision_gap", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
