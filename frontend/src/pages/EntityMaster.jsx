import React, { useEffect, useState } from "react";
import { api, fmtINR } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function EntityMaster() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/entities")
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load entities - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading />;
  return (
    <div data-testid="entity-master" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="Entity Master" />
      <Card className="p-5">
        <DataTable
          testidPrefix="ent-master"
          rows={items}
          searchKeys={["name", "code", "city"]}
          columns={[
            { key: "code", label: "Code", render: (r) => <span className="mono text-[11px] font-medium">{r.code}</span> },
            { key: "name", label: "Name" },
            { key: "city", label: "City" },
            { key: "region", label: "Region", render: (r) => <span className="mono text-[10px] uppercase">{r.region}</span> },
            { key: "parties_count", label: "Parties", align: "right" },
            { key: "total", label: "Total O/s", align: "right", render: (r) => fmtINR(r.total) },
          ]}
        />
      </Card>
    </div>
  );
}
