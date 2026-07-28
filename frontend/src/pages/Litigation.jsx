import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, KpiTile, RiskBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function Litigation() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/reports/legal").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  return (
    <div data-testid="litigation-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Legal"
        title="Litigation & Dispute Tracker"
        right={
          <Link to="/litigation/cases" className="mono text-[11px] uppercase border border-border px-3 py-2">
            Structured cases →
          </Link>
        }
      />
      <p className="text-sm text-muted-foreground -mt-2">
        Keyword exposure list. Prefer{" "}
        <Link className="underline" to="/litigation/cases">structured litigation cases</Link>{" "}
        for chronology and hearing alerts.
      </p>
      <div className="grid grid-cols-3 gap-3">
        <KpiTile tone="crit" label="Cases" value={d.count}/>
        <KpiTile tone="crit" label="Total Exposure" value={fmtINR(d.total_exposure)}/>
        <KpiTile tone="warn" label="Avg Exposure" value={fmtINR(d.count ? d.total_exposure / d.count : 0)}/>
      </div>
      <Card className="p-5">
        <DataTable testidPrefix="lit" rows={d.cases} searchKeys={["party","entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "risk_band", label: "Risk", render: r => <RiskBadge band={r.risk_band}/> },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => fmtINR(r.net_after_provision), sortable: true },
            { key: "ia_remark", label: "IA Status", render: r => <span className="text-xs">{r.ia_remark}</span> },
            { key: "reason", label: "Reason", render: r => <span className="text-xs text-muted-foreground line-clamp-2">{r.reason}</span> },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
