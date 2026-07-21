import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function NetExposure() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/parties?limit=500")
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load net exposure - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading/>;
  const totals = items.reduce((a, p) => ({
    total: a.total + (p.total||0), prepay: a.prepay + (p.prepayment||0), sd: a.sd + (p.security_deposit||0),
    net_os: a.net_os + (p.net_os||0), prov: a.prov + (p.provision||0), net_after: a.net_after + (p.net_after_provision||0),
  }), { total: 0, prepay: 0, sd: 0, net_os: 0, prov: 0, net_after: 0 });

  return (
    <div data-testid="net-exposure" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Receivables Assurance" title="Net Exposure Analysis"/>
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <KpiTile tone="ink" label="Total" value={fmtINR(totals.total)}/>
        <KpiTile tone="info" label="Less: Prepay" value={fmtINR(totals.prepay)}/>
        <KpiTile tone="info" label="Less: SD" value={fmtINR(totals.sd)}/>
        <KpiTile tone="warn" label="Net O/s" value={fmtINR(totals.net_os)}/>
        <KpiTile tone="warn" label="Less: Provision" value={fmtINR(totals.prov)}/>
        <KpiTile tone="crit" label="Net After Prov." value={fmtINR(totals.net_after)}/>
      </div>
      <Card className="p-5">
        <DataTable
          testidPrefix="netexp"
          rows={items}
          searchKeys={["party", "entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span>, sortable: true },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-slate-700">{entityName(r)}</span> },
            { key: "total", label: "Total", align: "right", render: r => fmtINR(r.total), sortable: true },
            { key: "prepayment", label: "Prepay", align: "right", render: r => fmtINR(r.prepayment) },
            { key: "security_deposit", label: "SD", align: "right", render: r => fmtINR(r.security_deposit) },
            { key: "net_os", label: "Net O/s", align: "right", render: r => <span className="text-amber-700">{fmtINR(r.net_os)}</span>, sortable: true },
            { key: "provision", label: "Provision", align: "right", render: r => fmtINR(r.provision) },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => <span className="font-medium text-red-700">{fmtINR(r.net_after_provision)}</span>, sortable: true },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
