import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, SeverityBadge } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function ControlLibrary() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const nav = useNavigate();

  useEffect(() => {
    api.get("/controls/library")
      .then((r) => setItems(r.data.items))
      .catch((e) => setError(e?.response?.data?.detail || "Failed to load control library"));
  }, []);

  if (error) return <LoadError message={error} onRetry={() => { setError(""); setItems(null); api.get("/controls/library").then((r) => setItems(r.data.items)).catch((e) => setError(e?.message || "Failed")); }} />;
  if (!items) return <Loading/>;
  return (
    <div data-testid="control-library" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Controls" title="Control Library" right={<span className="mono text-[11px] uppercase text-muted-foreground">{items.length} controls</span>}/>
      <Card className="p-5">
        <DataTable
          testidPrefix="ctrl-lib"
          rows={items}
          searchKeys={["id","title"]}
          onRowClick={(r) => nav(`/controls/library/${r.id}`)}
          filters={[{ key: "group", label: "Group", options: [...new Set(items.map(i => i.group))].map(g => ({ value: g, label: g })) }]}
          columns={[
            {
              key: "id",
              label: "Control ID",
              render: (r) => (
                <Link
                  to={`/controls/library/${r.id}`}
                  className="mono text-[11px] font-medium text-primary hover:underline"
                  onClick={(e) => e.stopPropagation()}
                  data-testid={`ctrl-lib-link-${r.id}`}
                >
                  {r.id}
                </Link>
              ),
            },
            { key: "group", label: "Group", render: r => <span className="mono text-[10px] uppercase text-muted-foreground">{r.group}</span> },
            { key: "title", label: "Description" },
            { key: "severity", label: "Severity", render: r => <SeverityBadge sev={r.severity}/> },
          ]}
        />
      </Card>
    </div>
  );
}
