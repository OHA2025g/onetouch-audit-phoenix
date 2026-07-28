import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function RepeatFindings() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/controls/failed").then(r => setItems(r.data.items.filter(i => i.count >= 8))); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="repeat-findings" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Quality" title="Repeat Findings" right={<span className="mono text-[11px] uppercase text-muted-foreground">Controls failing ≥ 8 times</span>}/>
      <Card className="p-5">
        <DataTable testidPrefix="repeat" rows={items}
          columns={[
            { key: "control_id", label: "Control", render: r => <span className="mono text-[11px] font-medium">{r.control_id}</span> },
            { key: "control_title", label: "Description" },
            { key: "group", label: "Group", render: r => <span className="mono text-[10px] uppercase">{r.group}</span> },
            { key: "count", label: "Occurrences", align: "right", render: r => <span className="text-crit font-medium">{r.count}</span>, sortable: true },
          ]}
          initialSort={{ key: "count", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
