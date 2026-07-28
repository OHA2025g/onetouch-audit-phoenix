import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName, entityFilterOptions } from "@/lib/entities";
import { useNavigate, useSearchParams } from "react-router-dom";
import { SectionHeader, Card, SeverityBadge, RiskBadge, StatusPill } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function Exceptions() {
  const [items, setItems] = useState(null);
  const nav = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const params = { limit: 600 };
    if (searchParams.get("status")) params.status = searchParams.get("status");
    if (searchParams.get("severity")) params.severity = searchParams.get("severity");
    if (searchParams.get("entity")) params.entity = searchParams.get("entity");
    if (searchParams.get("control_id")) params.control_id = searchParams.get("control_id");
    if (searchParams.get("control_title")) params.control_title = searchParams.get("control_title");
    api.get("/exceptions", { params }).then(r => setItems(r.data.items));
  }, [searchParams]);

  if (!items) return <Loading/>;
  const entities = [...new Set(items.map(i => i.entity))];
  return (
    <div data-testid="exceptions-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Controls"
        title="Exceptions"
        right={
          <span className="mono text-[11px] uppercase text-muted-foreground">
            {items.length} items{searchParams.get("status") ? ` · ${searchParams.get("status")}` : ""}
          </span>
        }
      />
      <Card className="p-5">
        <DataTable testidPrefix="exc" rows={items} searchKeys={["id","party","control_title"]}
          filters={[
            { key: "severity", label: "Severity", options: ["Critical","High","Medium","Low"].map(s => ({ value: s, label: s })) },
            { key: "entity", label: "Entity", options: entityFilterOptions(entities) },
            { key: "status", label: "Status", options: ["Open","Closed"].map(s => ({ value: s, label: s })) },
          ]}
          onRowClick={r => nav(`/exceptions/${r.id}`)}
          columns={[
            { key: "id", label: "ID", render: r => <span className="mono text-[11px] font-medium">{r.id}</span> },
            { key: "control_id", label: "Control", render: r => <span className="mono text-[10px] uppercase text-muted-foreground">{r.control_id}</span> },
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "ageing_bucket", label: "Bucket", render: r => <span className="mono text-[10px] uppercase">{r.ageing_bucket}</span> },
            { key: "severity", label: "Severity", render: r => <SeverityBadge sev={r.severity}/> },
            { key: "risk_band", label: "Risk", render: r => <RiskBadge band={r.risk_band}/> },
            { key: "net_after_provision", label: "Net Exp.", align: "right", render: r => fmtINR(r.net_after_provision), sortable: true },
            { key: "status", label: "Status", render: r => <StatusPill status={r.status}/> },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
