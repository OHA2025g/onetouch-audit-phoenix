import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function EvidenceReview() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/tasks?status=In Review&limit=400").then(r => setItems(r.data.items)); }, []);
  if (!items) return <Loading/>;
  return (
    <div data-testid="evidence-review" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Evidence" title="Evidence Review Queue"/>
      <Card className="p-5">
        <DataTable testidPrefix="ev-rev" rows={items} searchKeys={["id","party"]}
          columns={[
            { key: "id", label: "Task", render: r => <Link to={`/tasks/${r.id}`} className="mono text-[11px] text-blue-700 hover:underline">{r.id}</Link> },
            { key: "party", label: "Party" },
            { key: "evidence_uploaded", label: "Uploads", render: r => r.evidence_uploaded.length, align: "right" },
            { key: "evidence_sufficiency_score", label: "AI Score", align: "right", render: r => <span className={r.evidence_sufficiency_score >= 70 ? "text-emerald-700" : "text-amber-700"}>{r.evidence_sufficiency_score}/100</span>, sortable: true },
            { key: "department", label: "Dept", render: r => <span className="mono text-[10px] uppercase">{r.department}</span> },
          ]}
        />
      </Card>
    </div>
  );
}
