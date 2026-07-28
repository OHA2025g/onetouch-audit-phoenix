import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName, entityFilterOptions } from "@/lib/entities";
import { SectionHeader, Card, RiskBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { useNavigate, useSearchParams } from "react-router-dom";

export default function PartyRegister() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const nav = useNavigate();
  const [searchParams] = useSearchParams();

  const load = () => {
    setError("");
    setItems(null);
    const params = { limit: 500 };
    if (searchParams.get("risk_high") === "1") params.risk_high = 1;
    if (searchParams.get("risk")) params.risk = searchParams.get("risk");
    if (searchParams.get("entity")) params.entity = searchParams.get("entity");
    api.get("/parties", { params })
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load parties - sign in again if session expired"));
  };

  useEffect(() => { load(); }, [searchParams]);

  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading/>;

  const entities = [...new Set(items.map(i => i.entity))].sort();
  const bands = ["Low", "Moderate", "High", "Very High", "Critical"];
  const highOnly = searchParams.get("risk_high") === "1";

  return (
    <div data-testid="party-register" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Receivables Assurance"
        title="Party-wise Register"
        right={
          <span className="mono text-[11px] uppercase text-muted-foreground">
            {items.length} parties{highOnly ? " · high-risk filter" : " · live"}
          </span>
        }
      />
      <Card className="p-5">
        <DataTable
          testidPrefix="parties"
          rows={items}
          searchKeys={["party", "entity", "tcode"]}
          filters={[
            { key: "entity", label: "Entity", options: entityFilterOptions(entities) },
            { key: "risk_band", label: "Risk", options: bands.map(b => ({ value: b, label: b })) },
          ]}
          onRowClick={r => nav(`/parties/${r.id}`)}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span>, sortable: true },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "tcode", label: "T-Code", render: r => <span className="mono text-[11px] text-muted-foreground">{r.tcode}</span> },
            { key: "risk_band", label: "Risk", render: r => <RiskBadge band={r.risk_band}/> },
            { key: "total", label: "Total", align: "right", render: r => fmtINR(r.total), sortable: true },
            { key: "prepayment", label: "Prepay", align: "right", render: r => <span className="text-muted-foreground">{fmtINR(r.prepayment)}</span> },
            { key: "security_deposit", label: "SD", align: "right", render: r => <span className="text-muted-foreground">{fmtINR(r.security_deposit)}</span> },
            { key: "net_os", label: "Net O/s", align: "right", render: r => fmtINR(r.net_os), sortable: true },
            { key: "provision", label: "Provision", align: "right", render: r => <span className="text-warn">{fmtINR(r.provision)}</span> },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => <span className="font-medium">{fmtINR(r.net_after_provision)}</span>, sortable: true },
            { key: "ia_remark", label: "IA Remark", render: r => r.ia_remark ? <span className="text-xs">{r.ia_remark}</span> : <span className="mono text-[10px] uppercase text-crit">missing</span> },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
          pageSize={25}
          exportName="party-register.csv"
        />
      </Card>
    </div>
  );
}
