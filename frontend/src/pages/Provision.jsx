import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, KpiTile } from "@/components/Atoms";
import { Loading } from "@/pages/Cfo";
import { DataTable } from "@/components/DataTable";

export default function Provision() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/reports/provision").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="provision-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Provision" title="Provision Adequacy"/>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <KpiTile tone="info" label="Total Provision" value={fmtINR(d.total_provision)}/>
        <KpiTile tone="crit" label="Provision Gap" value={fmtINR(d.total_gap)}/>
        <KpiTile tone="warn" label="Parties Reviewed" value={d.items.length}/>
      </div>
      <Card className="p-5">
        <DataTable testidPrefix="prov" rows={d.items} searchKeys={["party","entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-slate-700">{entityName(r)}</span> },
            { key: "old_exposure", label: ">360d O/s", align: "right", render: r => fmtINR(r.old_exposure), sortable: true },
            { key: "provision", label: "Provision", align: "right", render: r => fmtINR(r.provision), sortable: true },
            { key: "provision_gap", label: "Gap", align: "right", render: r => <span className="text-red-600 font-medium">{fmtINR(r.provision_gap)}</span>, sortable: true },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => fmtINR(r.net_after_provision) },
          ]}
          initialSort={{ key: "provision_gap", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
