import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";

export default function SlaRules() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/config/sla-rules").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="sla-rules-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="SLA Rules"/>
      <Card>
        <table className="tbl">
          <thead><tr><th>Priority</th><th>Calendar Days</th><th>Review</th><th>Closure</th></tr></thead>
          <tbody>{Object.entries(d.rules).map(([k, v]) => (
            <tr key={k}><td className="mono text-[11px] uppercase font-medium">{k}</td><td>{v.calendar_days}d</td><td>{v.review_days}d</td><td>{v.closure_days}d</td></tr>
          ))}</tbody>
        </table>
      </Card>
    </div>
  );
}
