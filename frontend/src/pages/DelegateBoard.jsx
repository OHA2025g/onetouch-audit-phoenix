import React, { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, StatusPill, SeverityBadge, SLAIndicator } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";

const COLUMNS = ["Open", "In Review", "Closed"];

export default function DelegateBoard() {
  const [tasks, setTasks] = useState(null);
  const [users, setUsers] = useState([]);
  useEffect(() => {
    api.get("/tasks?limit=600").then(r => setTasks(r.data.items));
    api.get("/auth/users").then(r => setUsers(r.data.users));
  }, []);
  const byDelegate = useMemo(() => {
    if (!tasks) return {};
    const out = {};
    for (const t of tasks) {
      const d = t.delegate || "unassigned";
      out[d] = out[d] || { Open: [], "In Review": [], Closed: [] };
      out[d][t.status] = out[d][t.status] || [];
      out[d][t.status].push(t);
    }
    return out;
  }, [tasks]);
  if (!tasks) return <Loading/>;
  const userMap = Object.fromEntries(users.map(u => [u.id, u]));
  return (
    <div data-testid="delegate-board" className="space-y-6 fade-up">
      <SectionHeader eyebrow="Action Command Center" title="Delegate Board"/>
      <div className="space-y-4">
        {Object.entries(byDelegate).slice(0, 6).map(([del, lanes]) => (
          <Card key={del}>
            <div className="px-5 py-3 border-b border-border flex items-center justify-between">
              <div>
                <div className="eyebrow mb-0.5">Delegate</div>
                <div className="font-medium">{userMap[del]?.name || del} <span className="mono text-[10px] uppercase text-muted-foreground ml-2">{userMap[del]?.role || "-"}</span></div>
              </div>
              <div className="mono text-[10px] uppercase text-muted-foreground">{Object.values(lanes).flat().length} tasks</div>
            </div>
            <div className="grid grid-cols-3 divide-x">
              {COLUMNS.map(c => (
                <div key={c} className="p-3 min-h-[100px]">
                  <div className="eyebrow mb-2 flex items-center justify-between"><span>{c}</span><span>{lanes[c]?.length || 0}</span></div>
                  <div className="space-y-1.5">{(lanes[c] || []).slice(0, 4).map(t => (
                    <Link key={t.id} to={`/tasks/${t.id}`} className="block border border-border px-2 py-1.5 hover:border-primary">
                      <div className="text-xs truncate font-medium">{t.party}</div>
                      <div className="flex items-center gap-1 mt-1"><SeverityBadge sev={t.severity}/><SLAIndicator pct={t.sla_consumed_pct} escalation={t.escalation_level}/></div>
                    </Link>
                  ))}</div>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
