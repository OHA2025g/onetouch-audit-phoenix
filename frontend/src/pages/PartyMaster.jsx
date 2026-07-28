import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function PartyMaster() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/parties?limit=500")
      .then((r) => setItems(r.data.items))
      .catch(() => setError("Failed to load parties - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading />;
  return (
    <div data-testid="party-master" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="Party Master" />
      <Card className="p-5">
        <DataTable
          testidPrefix="party-master"
          rows={items}
          searchKeys={["party", "tcode"]}
          columns={[
            { key: "tcode", label: "T-Code", render: (r) => <span className="mono text-[11px]">{r.tcode}</span> },
            { key: "party", label: "Party", render: (r) => <span className="font-medium">{r.party}</span> },
            { key: "entity", label: "Mapped Entity", render: (r) => <span className="text-sm text-foreground/80">{entityName(r)}</span> },
            { key: "consider", label: "Consider", render: (r) => <span className="mono text-[10px] uppercase">{r.consider}</span> },
          ]}
        />
      </Card>
    </div>
  );
}
