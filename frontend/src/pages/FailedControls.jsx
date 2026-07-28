import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function FailedControls() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/controls/failed").then(r => setItems(r.data.items)); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="failed-controls" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Controls" title="Failed Controls"/>
      <Card className="p-5">
        <DataTable testidPrefix="failed" rows={items} searchKeys={["control_id","control_title"]}
          columns={[
            { key: "control_id", label: "Control", render: r => <span className="mono text-[11px] font-medium">{r.control_id}</span> },
            { key: "control_title", label: "Description" },
            { key: "group", label: "Group", render: r => <span className="mono text-[10px] uppercase text-muted-foreground">{r.group}</span> },
            { key: "count", label: "Exceptions", align: "right", render: r => <span className="text-crit font-medium">{r.count}</span>, sortable: true },
            { key: "exposure", label: "Net Exposure", align: "right", render: r => fmtINR(r.exposure), sortable: true },
          ]}
          initialSort={{ key: "count", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
