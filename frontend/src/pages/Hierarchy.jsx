import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";

export default function Hierarchy() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/config/hierarchy").then(r => setD(r.data)); }, []);
  if (!d) return <Loading/>;
  const order = ["CFO","Group IA Head","Department Head","Team Lead","Delegate","Finance Controller","Collection Manager","Legal Manager","Leasing Manager","External Auditor","Audit Committee","Admin"];
  return (
    <div data-testid="hierarchy-page" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Configuration" title="User Hierarchy & Roles"/>
      <Card>
        <CardHeader eyebrow="Chain" title="CFO → Department Head → Team Lead → Delegate"/>
        <div className="p-5 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {["CFO","Department Head","Team Lead","Delegate"].map(r => (
            <div key={r} className="border border-border p-4">
              <div className="eyebrow mb-2">{r}</div>
              {d.users_by_role[r]?.map(u => (
                <div key={u.id} className="text-sm py-1 border-b border-border last:border-b-0">
                  <div className="font-medium">{u.name}</div>
                  <div className="mono text-[10px] uppercase text-muted-foreground">{u.department}</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      </Card>
      <Card>
        <CardHeader eyebrow="All Roles" title="Org Directory"/>
        <table className="tbl">
          <thead><tr><th>Role</th><th>Users</th></tr></thead>
          <tbody>{order.map(r => (
            <tr key={r}><td className="mono text-[11px] uppercase font-medium">{r}</td>
              <td>{d.users_by_role[r]?.map(u => `${u.name} (${u.department})`).join(" · ") || "-"}</td></tr>
          ))}</tbody>
        </table>
      </Card>
    </div>
  );
}
