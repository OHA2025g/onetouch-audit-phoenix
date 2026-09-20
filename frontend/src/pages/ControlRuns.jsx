import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { Play } from "lucide-react";
import { toast } from "sonner";

export default function ControlRuns() {
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const nav = useNavigate();

  const fetch = () =>
    api.get("/controls/runs")
      .then((r) => setItems(r.data.items))
      .catch((e) => setError(e?.response?.data?.detail || "Failed to load control runs"));

  useEffect(() => { fetch(); }, []);

  const run = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const { data } = await api.post("/controls/run");
      const s = data.summary || {};
      const executed = s.executed ?? 0;
      const failedRows = data.total_failed ?? s.total_failed ?? 0;
      const controlsWithFails = (data.runs || []).filter((x) => (x.failed || 0) > 0).length;
      if (failedRows > 0) {
        toast.warning(
          `Controls completed · ${executed} executed · ${controlsWithFails} controls flagged · ${Number(failedRows).toLocaleString("en-IN")} exception rows`,
          { duration: 6000 },
        );
      } else {
        toast.success(`Controls completed · ${executed} executed · no exceptions`);
      }
      fetch();
    } catch (e) {
      toast.error(e?.response?.data?.detail || e?.message || "Control run failed");
    } finally {
      setBusy(false);
    }
  };

  if (error && !items) {
    return <LoadError message={error} onRetry={() => { setError(""); fetch(); }} />;
  }
  if (!items) return <Loading/>;
  return (
    <div data-testid="control-runs" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Controls" title="Control Runs" right={
        <button onClick={run} disabled={busy} className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 hover:brightness-110 flex items-center gap-1 disabled:opacity-50" data-testid="ctrl-runs-run"><Play size={11}/> {busy ? "Running…" : "Run All Now"}</button>
      }/>
      <Card className="p-5">
        <DataTable
          testidPrefix="runs"
          rows={items}
          searchKeys={["control_id","week","id"]}
          onRowClick={(r) => nav(`/controls/runs/${r.id}`)}
          columns={[
            {
              key: "control_id",
              label: "Control",
              render: (r) => (
                <div className="flex flex-col gap-0.5">
                  <Link
                    to={`/controls/runs/${r.id}`}
                    className="mono text-[11px] font-medium text-primary hover:underline"
                    onClick={(e) => e.stopPropagation()}
                    data-testid={`runs-link-${r.id}`}
                  >
                    {r.control_id}
                  </Link>
                  <Link
                    to={`/controls/library/${r.control_id}`}
                    className="mono text-[9px] uppercase text-muted-foreground hover:text-primary"
                    onClick={(e) => e.stopPropagation()}
                  >
                    Library →
                  </Link>
                </div>
              ),
            },
            { key: "week", label: "Run Week", render: r => <span className="mono text-[11px] uppercase">{r.week}</span> },
            { key: "tested", label: "Tested", align: "right" },
            { key: "passed", label: "Passed", align: "right", render: r => <span className="text-good">{r.passed}</span> },
            { key: "failed", label: "Failed", align: "right", render: r => <span className="text-crit font-medium">{r.failed}</span>, sortable: true },
            { key: "run_at", label: "Run At", render: r => <span className="mono text-[10px] text-muted-foreground">{new Date(r.run_at).toLocaleString("en-IN")}</span> },
          ]}
          initialSort={{ key: "failed", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
