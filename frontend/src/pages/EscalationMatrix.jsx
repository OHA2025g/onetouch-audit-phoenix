import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";

export default function EscalationMatrix() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/config/escalation-matrix").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="escalation-matrix-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="Escalation Matrix"/>
      <Card>
        <table className="tbl">
          <thead><tr><th>Level</th><th>Threshold</th><th>Recipients</th></tr></thead>
          <tbody>{d.matrix.map(m => (
            <tr key={m.level}><td className="mono text-[11px] uppercase font-medium">{m.level}</td><td className="mono">{m.threshold}%</td>
              <td><div className="flex flex-wrap gap-1.5">{m.recipients.map(r => <span key={r} className="mono text-[10px] uppercase px-2 py-0.5 bg-slate-100">{r}</span>)}</div></td></tr>
          ))}</tbody>
        </table>
      </Card>
    </div>
  );
}
