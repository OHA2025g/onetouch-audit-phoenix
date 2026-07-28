import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function Prepayment() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/parties?limit=500")
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load prepayments - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading/>;
  const f = items.filter(p => (p.prepayment||0) > 0);
  return (
    <div data-testid="prepay-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Receivables Assurance" title="Prepayment Review"/>
      <Card className="p-5">
        <DataTable testidPrefix="prepay" rows={f} searchKeys={["party","entity"]}
          columns={[
            { key: "party", label: "Party", render: r => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Entity", render: r => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "total", label: "Total", align: "right", render: r => fmtINR(r.total), sortable: true },
            { key: "prepayment", label: "Prepayment", align: "right", render: r => fmtINR(r.prepayment), sortable: true },
            { key: "net_os", label: "Net O/s", align: "right", render: r => fmtINR(r.net_os) },
          ]}
          initialSort={{ key: "prepayment", dir: "desc" }}
        />
      </Card>
    </div>
  );
}
