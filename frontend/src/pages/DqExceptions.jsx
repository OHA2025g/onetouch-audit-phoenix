import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader, StatusPill } from "@/components/Atoms";
import { RefreshCw } from "lucide-react";
import { toast } from "sonner";

export default function DqExceptions() {
  const [items, setItems] = useState([]);
  const [gate, setGate] = useState(null);
  const [severity, setSeverity] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    const params = { status: "open", limit: 300 };
    if (severity) params.severity = severity;
    api.get("/dq/exceptions", { params }).then((r) => {
      setItems(r.data.items || []);
      setGate(r.data.gate);
    });
  };

  useEffect(() => {
    load();
  }, [severity]);

  const runAudit = async () => {
    setBusy(true);
    try {
      const r = await api.post("/dq/audit", {});
      setGate(r.data.gate);
      toast.success(`Audit done - gate ${r.data.summary?.gate_status}`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Audit failed");
    } finally {
      setBusy(false);
    }
  };

  const resolve = async (id, status) => {
    try {
      await api.patch(`/dq/exceptions/${id}`, { status, note: `${status} from DQ UI` });
      toast.success(status);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Update failed");
    }
  };

  return (
    <div data-testid="dq-exceptions" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Controls · Data quality"
        title="DQ Exceptions"
        right={
          <button
            type="button"
            disabled={busy}
            onClick={runAudit}
            className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
          >
            <RefreshCw size={12} /> {busy ? "Auditing…" : "Re-run audit"}
          </button>
        }
      />

      {gate && (
        <Card className="p-4 flex flex-wrap gap-4 items-center justify-between">
          <div>
            <div className="text-sm font-medium">Gate · {gate.status}</div>
            <div className="text-xs text-muted-foreground">
              Critical {gate.critical} · Warn {gate.warn} · Info {gate.info}
              {gate.blocked ? " · BLOCKED for write-agents" : ""}
            </div>
          </div>
          <Link to="/workflow#controls" className="mono text-[10px] uppercase text-primary">
            Workflow Controls →
          </Link>
        </Card>
      )}

      <div className="flex gap-2">
        {["", "critical", "warn", "info"].map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => setSeverity(s)}
            className={`mono text-[10px] uppercase px-2 py-1 border ${severity === s ? "border-primary bg-secondary/60" : "border-border"}`}
          >
            {s || "all"}
          </button>
        ))}
      </div>

      <Card className="overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-secondary/60 mono text-[10px] uppercase text-muted-foreground">
            <tr>
              <th className="text-left px-3 py-2">Severity</th>
              <th className="text-left px-3 py-2">Code</th>
              <th className="text-left px-3 py-2">Party</th>
              <th className="text-left px-3 py-2">Message</th>
              <th className="text-left px-3 py-2">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((e) => (
              <tr key={e.id} data-testid={`dq-row-${e.id}`}>
                <td className="px-3 py-2">
                  <StatusPill status={e.severity === "critical" ? "Open" : "Closed"} />
                  <span className="mono text-[10px] ml-1 uppercase">{e.severity}</span>
                </td>
                <td className="px-3 py-2 mono text-[11px]">{e.code}</td>
                <td className="px-3 py-2">
                  {e.party_id ? (
                    <Link to={`/parties/${e.party_id}`} className="text-primary hover:underline">
                      {e.party || e.party_id}
                    </Link>
                  ) : (
                    e.party || "-"
                  )}
                </td>
                <td className="px-3 py-2 text-muted-foreground text-xs">{e.message}</td>
                <td className="px-3 py-2 space-x-1">
                  <button type="button" className="mono text-[9px] uppercase border px-1.5 py-0.5" onClick={() => resolve(e.id, "resolved")}>
                    Resolve
                  </button>
                  <button type="button" className="mono text-[9px] uppercase border px-1.5 py-0.5" onClick={() => resolve(e.id, "waived")}>
                    Waive
                  </button>
                </td>
              </tr>
            ))}
            {!items.length && (
              <tr>
                <td colSpan={5} className="px-3 py-8 text-center text-muted-foreground text-sm">
                  No open DQ exceptions for this filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
