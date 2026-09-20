import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import {
  Upload, RefreshCw, Bell, ArrowRightCircle, AlertTriangle, CheckCircle2, Clock,
} from "lucide-react";
import { cn } from "@/lib/utils";

function StatusBadge({ item }) {
  const closed = item.classification === "implemented_closed";
  return (
    <span
      className={cn(
        "text-[10px] mono uppercase px-1.5 py-0.5 border",
        closed
          ? "border-emerald-300 text-emerald-900 bg-emerald-50"
          : item.overdue
            ? "border-red-300 text-red-900 bg-red-50"
            : "border-amber-300 text-amber-900 bg-amber-50",
      )}
    >
      {closed ? "Implemented/Closed" : item.overdue ? "Open · Overdue" : "Open/Pending"}
    </span>
  );
}

export default function AtrTracker() {
  const [packs, setPacks] = useState([]);
  const [packId, setPackId] = useState("");
  const [pack, setPack] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [savingId, setSavingId] = useState("");
  const [rolling, setRolling] = useState(false);
  const [runningReminders, setRunningReminders] = useState(false);
  const [filter, setFilter] = useState("all"); // all | open | closed | overdue
  const [edit, setEdit] = useState(null);
  const fileRef = useRef(null);
  const seededRef = useRef(false);

  const loadDashboard = useCallback(async (id) => {
    const { data } = await api.get("/atr/dashboard", { params: id ? { pack_id: id } : {} });
    setDashboard(data);
  }, []);

  const loadPacks = useCallback(async () => {
    const { data } = await api.get("/atr/packs");
    return data.items || [];
  }, []);

  const loadPack = useCallback(async (id) => {
    if (!id) {
      setPack(null);
      return null;
    }
    const { data } = await api.get(`/atr/packs/${id}`);
    setPack(data);
    setPackId(id);
    return data;
  }, []);

  const refresh = useCallback(async (preferId) => {
    setLoading(true);
    try {
      if (!seededRef.current) {
        seededRef.current = true;
        try {
          await api.post("/atr/ensure-sample");
        } catch {
          /* sample optional if file missing */
        }
      }
      const list = await loadPacks();
      setPacks(list);
      const id = preferId || packId || list[0]?.id;
      if (id) {
        await loadPack(id);
        await loadDashboard(id);
      } else {
        await loadDashboard();
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load ATR"));
    } finally {
      setLoading(false);
    }
  }, [loadPacks, loadPack, loadDashboard, packId]);

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const items = useMemo(() => {
    const list = pack?.items || [];
    if (filter === "open") return list.filter((i) => i.classification !== "implemented_closed");
    if (filter === "closed") return list.filter((i) => i.classification === "implemented_closed");
    if (filter === "overdue") return list.filter((i) => i.overdue);
    return list;
  }, [pack, filter]);

  const onUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post("/atr/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(`Imported ${data.items?.length || 0} observations`);
      await refresh(data.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "ATR upload failed"));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const openEdit = (item) => {
    setEdit({
      id: item.id,
      classification: item.classification === "implemented_closed" ? "implemented_closed" : "open_pending",
      owner_status: item.owner_status || "",
      auditor_status: item.auditor_status || "",
      revised_target_date: item.revised_target_date || item.parsed_target_date || item.target_date || "",
      non_closure_reason: item.non_closure_reason || "",
      owner_email: item.owner_email || "",
      person_responsible: item.person_responsible || "",
      auditor_remarks: item.auditor_remarks || "",
    });
  };

  const saveEdit = async () => {
    if (!pack?.id || !edit?.id) return;
    setSavingId(edit.id);
    try {
      const { data } = await api.patch(`/atr/packs/${pack.id}/items/${edit.id}`, {
        classification: edit.classification,
        owner_status: edit.owner_status,
        auditor_status: edit.auditor_status,
        revised_target_date: edit.revised_target_date,
        non_closure_reason: edit.non_closure_reason,
        owner_email: edit.owner_email,
        person_responsible: edit.person_responsible,
        auditor_remarks: edit.auditor_remarks,
      });
      setPack(data);
      setEdit(null);
      await loadDashboard(data.id);
      toast.success("Observation updated — status reclassified");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Update failed"));
    } finally {
      setSavingId("");
    }
  };

  const rollForward = async () => {
    if (!pack?.id) return;
    if (!window.confirm("Roll forward all Open/Pending observations into the next quarter ATR?")) return;
    setRolling(true);
    try {
      const { data } = await api.post(`/atr/packs/${pack.id}/roll-forward`, {});
      toast.success(`Rolled ${data.added || 0} open observation(s) → ${data.pack?.period}`);
      await refresh(data.pack?.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Roll-forward failed"));
    } finally {
      setRolling(false);
    }
  };

  const runReminders = async () => {
    setRunningReminders(true);
    try {
      const { data } = await api.post("/atr/reminders/run");
      toast.success(data.message || `Reminders: ${data.sent_count || 0}`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Reminder run failed"));
    } finally {
      setRunningReminders(false);
    }
  };

  const totals = dashboard?.totals || {};

  return (
    <div className="space-y-6 fade-up" data-testid="atr-tracker">
      <SectionHeader
        eyebrow="Agentic AI Reporting"
        title="ATR Tracker"
        subtitle="Track open audit observations across periods — classify Implemented/Closed vs Open/Pending, revise targets, escalate overdue, and roll forward."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton type="button" onClick={() => refresh(packId)}>
              <RefreshCw size={12} /> Refresh
            </SecondaryButton>
            <SecondaryButton type="button" onClick={runReminders} disabled={runningReminders}>
              <Bell size={12} /> {runningReminders ? "Running…" : "Run reminders"}
            </SecondaryButton>
            <SecondaryButton type="button" onClick={rollForward} disabled={!pack || rolling}>
              <ArrowRightCircle size={12} /> {rolling ? "Rolling…" : "Roll forward"}
            </SecondaryButton>
            <PrimaryButton type="button" onClick={() => fileRef.current?.click()} disabled={uploading}>
              <Upload size={12} /> {uploading ? "Uploading…" : "Upload ATR Excel"}
            </PrimaryButton>
            <input
              ref={fileRef}
              type="file"
              accept=".xlsx,.xls,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              className="hidden"
              onChange={(e) => onUpload(e.target.files?.[0])}
            />
          </div>
        }
      />

      {loading && !pack ? (
        <Loading />
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            <KpiTile label="Open / Pending" value={String(totals.open ?? 0)} tone="warn" />
            <KpiTile label="Implemented / Closed" value={String(totals.closed ?? 0)} tone="good" />
            <KpiTile label="Overdue" value={String(totals.overdue ?? 0)} tone={(totals.overdue || 0) > 0 ? "crit" : "ink"} />
            <KpiTile label="Total tracked" value={String(totals.total ?? 0)} tone="ink" />
          </div>

          {((dashboard?.entity_scores || []).length > 0 || (dashboard?.by_entity || []).length > 0) && (
            <Card className="p-4 space-y-3">
              <div className="text-[10px] mono uppercase text-muted-foreground">By entity / business unit</div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm min-w-[640px]">
                  <thead>
                    <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                      <th className="text-left py-2 pr-3 font-medium">Entity</th>
                      <th className="text-right py-2 px-2 font-medium">Open</th>
                      <th className="text-right py-2 px-2 font-medium">Closed</th>
                      <th className="text-right py-2 px-2 font-medium">Overdue</th>
                      <th className="text-right py-2 px-2 font-medium">Process</th>
                      <th className="text-right py-2 px-2 font-medium">Action</th>
                      <th className="text-right py-2 px-2 font-medium">Score</th>
                      <th className="text-right py-2 pl-2 font-medium">Tier</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(dashboard.entity_scores || dashboard.by_entity || []).map((row) => (
                      <tr key={row.entity} className="border-b border-border/60">
                        <td className="py-2 pr-3">{row.entity}</td>
                        <td className="text-right px-2">{row.open}</td>
                        <td className="text-right px-2">{row.closed}</td>
                        <td className={cn("text-right px-2", row.overdue > 0 && "text-red-700 font-medium")}>{row.overdue}</td>
                        <td className="text-right px-2 mono text-xs">{row.process ?? "—"}</td>
                        <td className="text-right px-2 mono text-xs">{row.action ?? "—"}</td>
                        <td className="text-right px-2 mono text-xs font-medium">
                          {row.process != null || row.action != null ? (row.total ?? "—") : "—"}
                        </td>
                        <td className="text-right pl-2 text-xs">{row.tier || "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {(dashboard.aging) && (
                <div className="flex flex-wrap gap-2 pt-1 text-[11px] text-muted-foreground">
                  <span className="mono uppercase">Aging (open):</span>
                  <span>Not due {dashboard.aging.not_due || 0}</span>
                  <span>· 1–30d {dashboard.aging["1_30"] || 0}</span>
                  <span>· 31–60d {dashboard.aging["31_60"] || 0}</span>
                  <span>· 61–90d {dashboard.aging["61_90"] || 0}</span>
                  <span>· 90+ {dashboard.aging["90_plus"] || 0}</span>
                  <span>· No date {dashboard.aging.no_date || 0}</span>
                </div>
              )}
            </Card>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <label className="text-[10px] mono uppercase text-muted-foreground">ATR pack</label>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm min-w-[16rem]"
              value={packId}
              onChange={async (e) => {
                const id = e.target.value;
                setPackId(id);
                await loadPack(id);
                await loadDashboard(id);
              }}
            >
              {packs.map((p) => (
                <option key={p.id} value={p.id}>
                  {(p.entity || "Entity") + " · " + (p.period || "")} ({p.open_count ?? "?"} open)
                </option>
              ))}
            </select>
            <div className="flex flex-wrap gap-1 ml-auto">
              {[
                { id: "all", label: "All" },
                { id: "open", label: "Open" },
                { id: "overdue", label: "Overdue" },
                { id: "closed", label: "Closed" },
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  className={cn(
                    "text-[10px] mono uppercase px-2 py-1 border",
                    filter === f.id ? "border-ink bg-secondary" : "border-border text-muted-foreground",
                  )}
                  onClick={() => setFilter(f.id)}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>

          <Card className="p-0 overflow-hidden">
            <CardHeader
              eyebrow={pack?.entity || "ATR"}
              title={pack?.title || "Open audit observations"}
              right={<span className="text-[10px] mono">{items.length} shown</span>}
            />
            <div className="overflow-x-auto">
              <table className="w-full text-sm min-w-[960px]">
                <thead>
                  <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border bg-secondary/30">
                    <th className="text-left py-2 px-3 font-medium">#</th>
                    <th className="text-left py-2 px-2 font-medium">Period</th>
                    <th className="text-left py-2 px-2 font-medium">Area</th>
                    <th className="text-left py-2 px-2 font-medium">Risk</th>
                    <th className="text-left py-2 px-2 font-medium">Recommendation</th>
                    <th className="text-left py-2 px-2 font-medium">Owner</th>
                    <th className="text-left py-2 px-2 font-medium">Target</th>
                    <th className="text-left py-2 px-2 font-medium">Status</th>
                    <th className="text-left py-2 px-3 font-medium" />
                  </tr>
                </thead>
                <tbody>
                  {items.map((it) => (
                    <tr key={it.id} className="border-b border-border/70 hover:bg-secondary/20 align-top">
                      <td className="py-2 px-3 mono text-xs">{it.sr_no}</td>
                      <td className="py-2 px-2 text-xs whitespace-nowrap">{it.source_audit_period}</td>
                      <td className="py-2 px-2 text-xs max-w-[9rem]">{it.area}</td>
                      <td className="py-2 px-2 text-xs">{it.risk_rating}</td>
                      <td className="py-2 px-2 text-xs max-w-md">
                        <div className="line-clamp-3 whitespace-pre-wrap">{it.recommendation || it.observation || "—"}</div>
                        {it.non_closure_reason ? (
                          <div className="mt-1 text-[10px] text-amber-800">Reason: {it.non_closure_reason}</div>
                        ) : null}
                      </td>
                      <td className="py-2 px-2 text-xs">
                        <div>{it.person_responsible || "—"}</div>
                        {it.owner_email ? <div className="text-[10px] text-muted-foreground">{it.owner_email}</div> : null}
                      </td>
                      <td className="py-2 px-2 text-xs whitespace-nowrap">
                        <div className="flex items-center gap-1">
                          {it.overdue ? <AlertTriangle size={11} className="text-red-600" /> : <Clock size={11} className="text-muted-foreground" />}
                          {it.revised_target_date || it.parsed_target_date || it.target_date || "—"}
                        </div>
                        {it.days_overdue > 0 ? (
                          <div className="text-[10px] text-red-700">{it.days_overdue}d overdue</div>
                        ) : null}
                      </td>
                      <td className="py-2 px-2"><StatusBadge item={it} /></td>
                      <td className="py-2 px-3">
                        <SecondaryButton type="button" onClick={() => openEdit(it)}>
                          Update
                        </SecondaryButton>
                      </td>
                    </tr>
                  ))}
                  {!items.length && (
                    <tr>
                      <td colSpan={9} className="py-10 text-center text-sm text-muted-foreground">
                        No observations match this filter. Upload Sample 6 ATR Excel or change filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {(dashboard?.overdue_samples || []).length > 0 && (
            <Card className="p-4 space-y-2">
              <div className="flex items-center gap-2 text-sm font-medium">
                <AlertTriangle size={14} className="text-red-600" /> Overdue queue
              </div>
              <div className="divide-y divide-border border border-border rounded">
                {dashboard.overdue_samples.slice(0, 8).map((row) => (
                  <div key={row.item_id} className="px-3 py-2 text-sm flex flex-wrap gap-2 items-start">
                    <span className="mono text-[10px] text-muted-foreground">{row.entity}</span>
                    <span className="flex-1 min-w-[12rem]">{row.recommendation}</span>
                    <span className="text-[10px] mono text-red-700">{row.days_overdue}d · due {row.target_date}</span>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </>
      )}

      {edit && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-4">
          <Card className="w-full max-w-lg p-5 space-y-3 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-[10px] mono uppercase text-muted-foreground">Update observation</div>
                <div className="text-sm font-medium">Status · reason · revised target</div>
              </div>
              <button type="button" className="text-xs text-muted-foreground" onClick={() => setEdit(null)}>Close</button>
            </div>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Classification
              <select
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={edit.classification}
                onChange={(e) => setEdit((x) => ({ ...x, classification: e.target.value }))}
              >
                <option value="open_pending">Open / Pending</option>
                <option value="implemented_closed">Implemented / Closed</option>
              </select>
            </label>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Owner status
              <input
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={edit.owner_status}
                onChange={(e) => setEdit((x) => ({ ...x, owner_status: e.target.value }))}
              />
            </label>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Auditor status
              <input
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={edit.auditor_status}
                onChange={(e) => setEdit((x) => ({ ...x, auditor_status: e.target.value }))}
              />
            </label>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Revised target date
              <input
                type="date"
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={(() => {
                  const s = String(edit.revised_target_date || "");
                  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10);
                  return "";
                })()}
                onChange={(e) => setEdit((x) => ({ ...x, revised_target_date: e.target.value }))}
              />
            </label>
            {edit.classification === "open_pending" && (
              <label className="block text-[10px] mono uppercase text-muted-foreground">
                Reason for non-closure
                <textarea
                  className="mt-1 w-full border border-border px-2 py-2 text-sm min-h-[4rem]"
                  value={edit.non_closure_reason}
                  onChange={(e) => setEdit((x) => ({ ...x, non_closure_reason: e.target.value }))}
                  placeholder="Why this observation remains open…"
                />
              </label>
            )}
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Owner email (reminders)
              <input
                type="email"
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={edit.owner_email}
                onChange={(e) => setEdit((x) => ({ ...x, owner_email: e.target.value }))}
                placeholder="owner@company.com"
              />
            </label>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Person responsible
              <input
                className="mt-1 w-full border border-border px-2 py-2 text-sm"
                value={edit.person_responsible}
                onChange={(e) => setEdit((x) => ({ ...x, person_responsible: e.target.value }))}
              />
            </label>
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Auditor remarks
              <textarea
                className="mt-1 w-full border border-border px-2 py-2 text-sm min-h-[3rem]"
                value={edit.auditor_remarks}
                onChange={(e) => setEdit((x) => ({ ...x, auditor_remarks: e.target.value }))}
              />
            </label>
            <div className="flex gap-2 pt-2 border-t border-border">
              <PrimaryButton type="button" disabled={!!savingId} onClick={saveEdit}>
                <CheckCircle2 size={14} /> {savingId ? "Saving…" : "Save update"}
              </PrimaryButton>
              <SecondaryButton type="button" onClick={() => setEdit(null)}>Cancel</SecondaryButton>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
