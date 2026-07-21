import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";

export default function RiskRules() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setD(null);
    api.get("/config/risk-rules")
      .then((r) => setD(r.data))
      .catch(() => setError("Failed to load risk rules - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!d) return <Loading />;
  return (
    <div data-testid="risk-rules-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="Risk Scoring Rules" />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <div className="px-5 py-3 border-b border-slate-200 eyebrow">Risk Bands</div>
          <table className="tbl">
            <thead>
              <tr>
                <th>Band</th>
                <th>Range</th>
              </tr>
            </thead>
            <tbody>
              {(d.bands || []).map((b) => (
                <tr key={b.band}>
                  <td className="mono text-[11px] uppercase font-medium">{b.band}</td>
                  <td className="mono">{b.range}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card>
          <div className="px-5 py-3 border-b border-slate-200 eyebrow">Scoring Drivers</div>
          <ul className="p-5 space-y-1 text-sm">
            {(d.drivers || []).map((x) => (
              <li key={x} className="border-b border-slate-100 pb-1">
                • {x}
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  );
}
