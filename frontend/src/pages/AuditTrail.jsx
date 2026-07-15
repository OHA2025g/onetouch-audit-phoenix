import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading } from "@/pages/Cfo";
import { DataTable } from "@/components/DataTable";

export default function AuditTrail() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/audit-trail?limit=400").then(r => setItems(r.data.items)); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="audit-trail-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Compliance" title="Audit Trail"/>
      <Card className="p-5">
        <DataTable testidPrefix="audit" rows={items} searchKeys={["event","actor","task_id","details"]}
          columns={[
            { key: "at", label: "At", render: r => <span className="mono text-[10px] text-slate-500">{new Date(r.at).toLocaleString("en-IN")}</span> },
            { key: "event", label: "Event", render: r => <span className="mono text-[10px] uppercase font-medium">{r.event}</span> },
            { key: "actor", label: "Actor", render: r => <span className="text-xs">{r.actor}</span> },
            { key: "task_id", label: "Task", render: r => r.task_id ? <span className="mono text-[10px]">{r.task_id}</span> : "—" },
            { key: "details", label: "Details", render: r => <span className="text-xs text-slate-600">{r.details}</span> },
          ]}
        />
      </Card>
    </div>
  );
}
