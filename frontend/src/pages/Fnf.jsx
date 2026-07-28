import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, KpiTile, RiskBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function Fnf() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/reports/fnf").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="fnf-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Leasing"
        title="Brand Exit / F&F Tracker"
        right={
          <Link to="/exits" className="mono text-[11px] uppercase border border-border px-3 py-2">
            Structured cases →
          </Link>
        }
      />
      <p className="text-sm text-muted-foreground -mt-2">
        Keyword exposure list. Prefer{" "}
        <Link className="underline" to="/exits">structured exit cases</Link>{" "}
        with frozen dues snapshot and close checklist.
      </p>
      <div className="grid grid-cols-2 gap-3">
        <KpiTile tone="warn" label="F&F Cases" value={d.count}/>
        <KpiTile tone="warn" label="F&F Exposure" value={fmtINR(d.total_exposure)}/>
      </div>
      <Card className="p-5">
        <DataTable testidPrefix="fnf" rows={d.cases} searchKeys={["party","entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "risk_band", label: "Risk", render: r => <RiskBadge band={r.risk_band}/> },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => fmtINR(r.net_after_provision), sortable: true },
            { key: "ia_remark", label: "Status", render: r => <span className="text-xs">{r.ia_remark}</span> },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
