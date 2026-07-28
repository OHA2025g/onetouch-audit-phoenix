import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function EvidenceRequests() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/tasks?limit=600").then(r => setItems(r.data.items.filter(t => !t.evidence_uploaded.length && t.status !== "Closed"))); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="evidence-requests" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Evidence" title="Evidence Requests" right={<span className="mono text-[11px] uppercase text-muted-foreground">{items.length} pending</span>}/>
      <Card className="p-5">
        <DataTable testidPrefix="ev-req" rows={items} searchKeys={["id","party"]}
          columns={[
            { key: "id", label: "Task", render: r => <Link to={`/tasks/${r.id}`} className="mono text-[11px] text-primary hover:underline">{r.id}</Link> },
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "evidence_required", label: "Required Evidence", render: r => <div className="flex flex-wrap gap-1">{r.evidence_required.map(t => <span key={t} className="mono text-[10px] uppercase px-1.5 py-0.5 bg-secondary">{t}</span>)}</div> },
            { key: "priority", label: "Pri", render: r => <span className="mono text-[10px] uppercase">{r.priority}</span> },
            { key: "sla_consumed_pct", label: "SLA %", align: "right", render: r => <span className="tabular-nums mono">{r.sla_consumed_pct}%</span>, sortable: true },
          ]}
          initialSort={{ key: "sla_consumed_pct", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
