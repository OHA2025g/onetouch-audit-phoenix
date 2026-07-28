import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { Play } from "lucide-react";
import { toast } from "sonner";

export default function ControlRuns() {
  const [items, setItems] = useState(null);
  const fetch = () => api.get("/controls/runs").then(r => setItems(r.data.items));
  useEffect(() => { fetch(); }, []);
  const run = async () => {
    const { data } = await api.post("/controls/run");
    toast.success(`Re-run done · ${data.total_failed} exceptions detected`);
    fetch();
  };
  if (!items) return <Loading/>;
  return (
    <div data-testid="control-runs" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Controls" title="Control Runs" right={
        <button onClick={run} className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 hover:brightness-110 flex items-center gap-1" data-testid="ctrl-runs-run"><Play size={11}/> Run All Now</button>
      }/>
      <Card className="p-5">
        <DataTable testidPrefix="runs" rows={items} searchKeys={["control_id","week"]}
          columns={[
            { key: "control_id", label: "Control", render: r => <span className="mono text-[11px] font-medium">{r.control_id}</span> },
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
