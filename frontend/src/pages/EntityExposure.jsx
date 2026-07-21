import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function EntityExposure() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/entities")
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load entity exposure - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading/>;
  return (
    <div data-testid="entity-exposure" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Receivables Assurance" title="Entity Exposure"/>
      <Card className="p-5">
        <DataTable
          testidPrefix="entities"
          rows={items}
          searchKeys={["name", "city"]}
          filters={[{ key: "region", label: "Region", options: [...new Set(items.map(i => i.region))].map(r => ({ value: r, label: r })) }]}
          columns={[
            { key: "name", label: "Entity", render: r => <span className="font-medium">{r.name}</span>, sortable: true },
            { key: "city", label: "City" },
            { key: "region", label: "Region", render: r => <span className="mono text-[11px] uppercase">{r.region}</span> },
            { key: "parties_count", label: "Parties", align: "right", sortable: true },
            { key: "total", label: "Total", align: "right", render: r => fmtINR(r.total), sortable: true },
            { key: "exp_90", label: ">90d", align: "right", render: r => <span className="text-amber-700">{fmtINR(r.exp_90)}</span>, sortable: true },
            { key: "net_after_provision", label: "Net After Prov.", align: "right", render: r => <span className="font-medium">{fmtINR(r.net_after_provision)}</span>, sortable: true },
            { key: "high_risk", label: "High Risk", align: "right", render: r => <span className="text-red-600 font-medium">{r.high_risk}</span>, sortable: true },
          ]}
          initialSort={{ key: "net_after_provision", dir: "desc" }}
          exportName="entity-exposure.csv"
        />
      </Card>
    </div>
  );
}
