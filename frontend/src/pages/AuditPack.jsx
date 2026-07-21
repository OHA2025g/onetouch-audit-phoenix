import React, { useEffect, useState } from "react";
import { api, downloadExport } from "@/lib/api";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { Download } from "lucide-react";
import { toast } from "sonner";

export default function AuditPack() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setD(null);
    api.get("/reports/audit-committee")
      .then((r) => setD(r.data))
      .catch(() => setError("Failed to load evidence pack - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!d) return <Loading />;
  return (
    <div data-testid="audit-evidence-pack" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Evidence"
        title="Audit Evidence Pack"
        right={
          <button
            onClick={async () => {
              try {
                await downloadExport("/exports/audit-pack.pdf", "onetouch-audit-pack.pdf", {});
                toast.success("PDF downloaded");
              } catch {
                toast.error("PDF export failed");
              }
            }}
            className="mono text-[11px] uppercase border border-slate-300 px-3 py-2 hover:border-blue-700 flex items-center gap-1"
            data-testid="audit-pack-export"
          >
            <Download size={11} /> PDF
          </button>
        }
      />
      <Card>
        <CardHeader eyebrow="External Auditor View" title="Compiled Evidence Index" />
        <table className="tbl">
          <thead>
            <tr>
              <th>Section</th>
              <th>Count</th>
              <th>Exposure</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Critical Exposure</td>
              <td>{d.critical_count}</td>
              <td>₹{(d.critical_exposure / 1e7).toFixed(2)} Cr</td>
            </tr>
            <tr>
              <td>Litigation Cases</td>
              <td>{d.litigation_cases}</td>
              <td>₹{(d.litigation_exposure / 1e7).toFixed(2)} Cr</td>
            </tr>
            <tr>
              <td>F&F / Brand Exit</td>
              <td>{d.fnf_cases}</td>
              <td>₹{(d.fnf_exposure / 1e7).toFixed(2)} Cr</td>
            </tr>
            <tr>
              <td>Waiver Discussions</td>
              <td>{d.waiver_cases}</td>
              <td>₹{(d.waiver_exposure / 1e7).toFixed(2)} Cr</td>
            </tr>
            <tr>
              <td>Missing Reason</td>
              <td>{d.missing_reason}</td>
              <td>-</td>
            </tr>
            <tr>
              <td>Missing IA Remark</td>
              <td>{d.missing_ia_remark}</td>
              <td>-</td>
            </tr>
            <tr>
              <td>SLA Breached Tasks</td>
              <td>{d.breached_sla}</td>
              <td>-</td>
            </tr>
          </tbody>
        </table>
      </Card>
    </div>
  );
}
