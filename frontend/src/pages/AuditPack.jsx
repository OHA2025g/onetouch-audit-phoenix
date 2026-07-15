import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { Loading } from "@/pages/Cfo";
import { Download } from "lucide-react";

export default function AuditPack() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/reports/audit-committee").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="audit-evidence-pack" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Evidence" title="Audit Evidence Pack" right={<button onClick={() => window.print()} className="mono text-[11px] uppercase border border-slate-300 px-3 py-2 hover:border-blue-700 flex items-center gap-1" data-testid="audit-pack-export"><Download size={11}/> Export</button>}/>
      <Card>
        <CardHeader eyebrow="External Auditor View" title="Compiled Evidence Index"/>
        <table className="tbl">
          <thead><tr><th>Section</th><th>Count</th><th>Exposure</th></tr></thead>
          <tbody>
            <tr><td>Critical Exposure</td><td>{d.critical_count}</td><td>₹{(d.critical_exposure/1e7).toFixed(2)} Cr</td></tr>
            <tr><td>Litigation Cases</td><td>{d.litigation_cases}</td><td>₹{(d.litigation_exposure/1e7).toFixed(2)} Cr</td></tr>
            <tr><td>F&F / Brand Exit</td><td>{d.fnf_cases}</td><td>₹{(d.fnf_exposure/1e7).toFixed(2)} Cr</td></tr>
            <tr><td>Waiver Discussions</td><td>{d.waiver_cases}</td><td>₹{(d.waiver_exposure/1e7).toFixed(2)} Cr</td></tr>
            <tr><td>Missing Reason</td><td>{d.missing_reason}</td><td>—</td></tr>
            <tr><td>Missing IA Remark</td><td>{d.missing_ia_remark}</td><td>—</td></tr>
            <tr><td>SLA Breached Tasks</td><td>{d.breached_sla}</td><td>—</td></tr>
          </tbody>
        </table>
      </Card>
    </div>
  );
}
