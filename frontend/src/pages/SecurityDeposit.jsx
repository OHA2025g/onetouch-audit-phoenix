import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading } from "@/pages/Cfo";
import { DataTable } from "@/components/DataTable";

export default function SecurityDeposit() {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get("/parties?limit=500").then(r => setItems(r.data.items)); }, []);
  if (!items) return <Loading/>;
  const filtered = items.filter(p => (p.security_deposit||0) > 0 || (p.total||0) > 5000000);
  return (
    <div data-testid="sd-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Receivables Assurance" title="Security Deposit Review"/>
      <Card className="p-5">
        <DataTable testidPrefix="sd" rows={filtered.map(p => ({ ...p, sd_coverage: p.security_deposit / Math.max(1, p.total) * 100 }))}
          searchKeys={["party","entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span>, sortable: true },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-slate-700">{entityName(r)}</span> },
            { key: "total", label: "Total", align: "right", render: r => fmtINR(r.total), sortable: true },
            { key: "security_deposit", label: "SD", align: "right", render: r => fmtINR(r.security_deposit), sortable: true },
            { key: "sd_coverage", label: "SD Coverage %", align: "right", render: r => <span className={r.sd_coverage < 20 ? "text-red-600 font-medium" : "text-slate-700"}>{r.sd_coverage.toFixed(1)}%</span>, sortable: true },
          ]}
          initialSort={{ key: "total", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
