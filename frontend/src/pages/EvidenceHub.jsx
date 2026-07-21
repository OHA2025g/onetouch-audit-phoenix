import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function EvidenceHub() {
  const [tasks, setTasks] = useState(null);
  useEffect(() => { api.get("/tasks?limit=600").then(r => setTasks(r.data.items)); }, []);
  if (!tasks) return <Loading/>;
  const reviewed = tasks.filter(t => t.evidence_uploaded.length).length;
  const pending = tasks.filter(t => !t.evidence_uploaded.length && t.status !== "Closed").length;
  const sufficient = tasks.filter(t => t.evidence_sufficiency_score >= 70).length;
  return (
    <div data-testid="evidence-hub" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Evidence" title="Evidence Hub"/>
      <div className="grid grid-cols-3 gap-3">
        <KpiTile tone="warn" label="Pending Evidence" value={pending}/>
        <KpiTile tone="info" label="With Evidence" value={reviewed}/>
        <KpiTile tone="good" label="Sufficient (≥70)" value={sufficient}/>
      </div>
      <Card className="p-5">
        <DataTable testidPrefix="ev-hub" rows={tasks} searchKeys={["id","party","title"]}
          columns={[
            { key: "id", label: "Task", render: r => <Link to={`/tasks/${r.id}`} className="mono text-[11px] text-blue-700 hover:underline">{r.id}</Link> },
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "department", label: "Dept", render: r => <span className="mono text-[10px] uppercase">{r.department}</span> },
            { key: "evidence_required", label: "Required", render: r => <span className="text-xs">{r.evidence_required.length}</span>, align: "right" },
            { key: "evidence_uploaded", label: "Uploaded", render: r => <span className="text-xs">{r.evidence_uploaded.length}</span>, align: "right" },
            { key: "evidence_sufficiency_score", label: "Score", align: "right", render: r => <span className={r.evidence_sufficiency_score >= 70 ? "text-emerald-700 font-medium" : "text-amber-700"}>{r.evidence_sufficiency_score}/100</span>, sortable: true },
          ]}
          initialSort={{ key: "evidence_sufficiency_score", dir: "asc" }}
        />
      </Card>
    </div>
  );
}
