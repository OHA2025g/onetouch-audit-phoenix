import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card, SeverityBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function ControlLibrary() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/controls/library").then(r => setItems(r.data.items)); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="control-library" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Controls" title="Control Library" right={<span className="mono text-[11px] uppercase text-muted-foreground">{items.length} controls</span>}/>
      <Card className="p-5">
        <DataTable testidPrefix="ctrl-lib" rows={items} searchKeys={["id","title"]}
          filters={[{ key: "group", label: "Group", options: [...new Set(items.map(i => i.group))].map(g => ({ value: g, label: g })) }]}
          columns={[
            { key: "id", label: "Control ID", render: r => <span className="mono text-[11px] font-medium">{r.id}</span> },
            { key: "group", label: "Group", render: r => <span className="mono text-[10px] uppercase text-muted-foreground">{r.group}</span> },
            { key: "title", label: "Description" },
            { key: "severity", label: "Severity", render: r => <SeverityBadge sev={r.severity}/> },
          ]}
        />
      </Card>
    </div>
  );
}
