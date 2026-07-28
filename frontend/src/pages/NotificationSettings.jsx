import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";

export default function NotificationSettings() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => {
    setError("");
    setItems(null);
    api.get("/notifications?limit=200")
      .then((r) => setItems(r.data.items || []))
      .catch(() => setError("Failed to load notifications - sign in again if session expired"));
  };
  useEffect(() => { load(); }, []);
  if (error) return <LoadError message={error} onRetry={load} />;
  if (!items) return <Loading />;
  return (
    <div data-testid="notifications-settings" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="Notification Center" />
      <Card className="p-5">
        <DataTable
          testidPrefix="notif"
          rows={items}
          searchKeys={["title", "type"]}
          columns={[
            { key: "type", label: "Type", render: (r) => <span className="mono text-[10px] uppercase">{r.type}</span> },
            { key: "title", label: "Title" },
            { key: "severity", label: "Severity", render: (r) => <span className="mono text-[10px] uppercase">{r.severity}</span> },
            {
              key: "recipients",
              label: "Recipients",
              render: (r) => <span className="text-xs text-muted-foreground">{(r.recipients || []).join(", ")}</span>,
            },
            {
              key: "created_at",
              label: "At",
              render: (r) => (
                <span className="mono text-[10px]">{r.created_at ? new Date(r.created_at).toLocaleString("en-IN") : "-"}</span>
              ),
            },
          ]}
        />
      </Card>
    </div>
  );
}
