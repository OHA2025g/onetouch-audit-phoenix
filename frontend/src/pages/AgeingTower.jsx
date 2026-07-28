import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { Card, CardHeader, KpiTile, PageHeader } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";

export default function AgeingTower() {
  const [s, setS] = useState(null);
  const [c, setC] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setS(null);
    setC(null);
    Promise.all([api.get("/ageing/summary"), api.get("/dashboard/cfo")])
      .then(([a, b]) => { setS(a.data); setC(b.data); })
      .catch(() => setError("Failed to load ageing data"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!s || !c) return <Loading/>;
  const k = c.kpis;

  return (
    <div data-testid="ageing-tower" className="space-y-6 fade-up">
      <PageHeader
        eyebrow="Receivables Assurance"
        title="Ageing Control Tower"
        subtitle="Bucket concentration across the portfolio - scan >360d and entity residual exposure first"
      />
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiTile testid="age-total" tone="ink" label="Total Ageing" value={fmtINR(k.total_debtor_ageing)}/>
        <KpiTile testid="age-90" tone="warn" label=">90 days" value={fmtINR(k.exposure_90)}/>
        <KpiTile testid="age-360" tone="crit" label=">360 days" value={fmtINR(k.exposure_360)}/>
        <KpiTile testid="age-730" tone="crit" label=">730 days" value={fmtINR(k.exposure_730)}/>
      </div>

      <Card>
        <CardHeader eyebrow="Bucket Distribution" title="Ageing Waterfall"/>
        <div className="p-4">
          <ResponsiveContainer width="100%" height={320}>
            <BarChart data={s.buckets}>
              <CartesianGrid strokeDasharray="2 2" stroke="hsl(35 12% 88%)"/>
              <XAxis dataKey="bucket" tick={{ fontSize: 11, fontFamily: "JetBrains Mono", fill: "hsl(220 12% 42%)" }}/>
              <YAxis tickFormatter={v => `${(v/1e7).toFixed(0)}Cr`} tick={{ fontSize: 10, fill: "hsl(220 12% 42%)" }}/>
              <Tooltip formatter={v => fmtINR(v)} contentStyle={{ fontSize: 11, borderColor: "hsl(35 12% 86%)", background: "hsl(40 30% 99%)" }}/>
              <Bar dataKey="amount">{s.buckets.map((d, i) => <Cell key={i} fill={i < 3 ? "hsl(158 55% 36%)" : i < 4 ? "hsl(36 92% 46%)" : "hsl(0 72% 48%)"}/>)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card>
        <CardHeader eyebrow="Entity Breakdown" title="Entity-wise Ageing"/>
        <div className="overflow-x-auto">
          <table className="tbl">
            <thead><tr><th>Entity</th><th>Region</th><th>Parties</th><th>Total</th><th>&gt;90d</th><th>&gt;360d</th><th>Net After Prov.</th></tr></thead>
            <tbody>{c.entity_exposure.map(e => (
              <tr key={e.entity}>
                <td className="font-medium text-left">{entityName(e)}</td>
                <td className="mono text-[11px] text-muted-foreground uppercase">-</td>
                <td>{e.parties}</td>
                <td className="tabular-nums">{fmtINR(e.total)}</td>
                <td className="tabular-nums text-warn">{fmtINR(e.exp_90)}</td>
                <td className="tabular-nums text-crit">{fmtINR(e.exp_360)}</td>
                <td className="tabular-nums font-medium">{fmtINR(e.net_after)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
