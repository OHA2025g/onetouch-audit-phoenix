import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, PageHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import OpsWorkflowSteps from "@/components/OpsWorkflowSteps";
import { DonutSimple } from "@/components/charts/DonutSimple";
import { EntityHBar } from "@/components/charts/EntityHBar";
import { toast } from "sonner";
import { Upload, RefreshCw, Archive, Trash2, Save, BookOpen } from "lucide-react";

const EMPTY_EDIT = {
  title: "",
  entity: "",
  unit: "",
  period: "",
  fy: "",
  location: "",
  status: "active",
  notes: "",
};

export default function PriorAudits() {
  const [items, setItems] = useState([]);
  const [insights, setInsights] = useState(null);
  const [selected, setSelected] = useState(null);
  const [edit, setEdit] = useState(EMPTY_EDIT);
  const [statusFilter, setStatusFilter] = useState("active");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileRef = useRef(null);

  const refresh = useCallback(async (preferId) => {
    setLoading(true);
    try {
      const [{ data: list }, { data: dash }] = await Promise.all([
        api.get("/prior-audits", { params: { status: statusFilter, limit: 100 } }),
        api.get("/prior-audits/insights"),
      ]);
      const rows = list.items || [];
      setItems(rows);
      setInsights(dash);
      const id = preferId || selected?.id;
      const match = rows.find((r) => r.id === id);
      if (match) {
        const { data } = await api.get(`/prior-audits/${match.id}`);
        setSelected(data);
        setEdit({
          title: data.title || "",
          entity: data.entity || "",
          unit: data.unit || "",
          period: data.period || "",
          fy: data.fy || "",
          location: data.location || "",
          status: data.status || "active",
          notes: data.notes || "",
        });
      } else if (!preferId) {
        setSelected(null);
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load prior audits"));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, selected?.id]);

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const openReport = async (id) => {
    const { data } = await api.get(`/prior-audits/${id}`);
    setSelected(data);
    setEdit({
      title: data.title || "",
      entity: data.entity || "",
      unit: data.unit || "",
      period: data.period || "",
      fy: data.fy || "",
      location: data.location || "",
      status: data.status || "active",
      notes: data.notes || "",
    });
  };

  const onUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post("/prior-audits/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      if (data.already_exists) {
        toast.message("This report is already in the prior-year archive");
      } else {
        toast.success(`Stored ${data.period || data.source_filename} · ${data.finding_count} findings`);
      }
      await refresh(data.id);
      if (data.id) await openReport(data.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const save = async () => {
    if (!selected?.id) return;
    setSaving(true);
    try {
      const { data } = await api.patch(`/prior-audits/${selected.id}`, edit);
      setSelected(data);
      toast.success("Prior report updated");
      await refresh(data.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id) => {
    try {
      await api.delete(`/prior-audits/${id}`);
      toast.success("Removed from archive");
      if (selected?.id === id) setSelected(null);
      await refresh();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Delete failed"));
    }
  };

  const setField = (key, value) => setEdit((prev) => ({ ...prev, [key]: value }));
  const totals = insights?.rating_totals || {};

  return (
    <div className="space-y-6 fade-up" data-testid="prior-audits">
      <PageHeader
        eyebrow="Operational Work · Step 0"
        title="Prior years audit data"
        subtitle="Upload and maintain earlier quarter and year Internal Audit reports before building the IA Scope Pack."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton type="button" onClick={() => refresh(selected?.id)}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
            <PrimaryButton type="button" disabled={uploading} onClick={() => fileRef.current?.click()}>
              <Upload size={14} /> {uploading ? "Uploading…" : "Upload prior report"}
            </PrimaryButton>
            <SecondaryButton as={Link} to="/operations/ia-scope">
              <BookOpen size={14} /> Continue to IA Scope
            </SecondaryButton>
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,application/pdf"
              className="hidden"
              onChange={(e) => onUpload(e.target.files?.[0])}
            />
          </div>
        }
      />

      <OpsWorkflowSteps active="/operations/prior-audits" />

      {loading && !insights ? (
        <Loading />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <KpiTile label="Reports" value={String(insights?.report_count ?? items.length)} tone="ink" />
            <KpiTile label="Findings" value={String(insights?.finding_count ?? 0)} tone="ink" />
            <KpiTile label="High" value={String(totals.High ?? 0)} tone="crit" />
            <KpiTile label="Medium" value={String(totals.Medium ?? 0)} tone="warn" />
            <KpiTile label="Recurring" value={String((insights?.recurring_issues || []).length)} tone="ink" />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-4">
              <CardHeader eyebrow="Trend" title="Findings by prior period" />
              <EntityHBar series={insights?.trend_series || []} valueIsMoney={false} height={260} />
            </Card>
            <Card className="p-4">
              <CardHeader eyebrow="Risk assessment" title="Rating mix across the archive" />
              <DonutSimple series={insights?.by_rating || []} height={260} />
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card className="p-4 space-y-2">
              <CardHeader eyebrow="Recurring issues" title="Themes seen in more than one period" />
              <div className="overflow-x-auto max-h-[22rem]">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                      <th className="text-left py-1">Area</th>
                      <th className="text-left py-1">Issue</th>
                      <th className="text-left py-1">Rating</th>
                      <th className="text-left py-1">Periods</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(insights?.recurring_issues || []).map((row) => (
                      <tr key={`${row.area}-${row.title}`} className="border-b border-border/50 align-top">
                        <td className="py-1 pr-2">{row.area}</td>
                        <td className="py-1 pr-2">{row.title}</td>
                        <td className="py-1 pr-2">{row.max_rating}</td>
                        <td className="py-1">{(row.periods || []).join(", ")}</td>
                      </tr>
                    ))}
                    {!(insights?.recurring_issues || []).length && (
                      <tr>
                        <td colSpan={4} className="py-6 text-center text-muted-foreground">
                          Upload at least two periods to surface recurring issues.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Card>
            <Card className="p-4 space-y-2">
              <CardHeader eyebrow="Planning" title="Focus areas for the next IA Scope" />
              <div className="space-y-2 max-h-[22rem] overflow-y-auto">
                {(insights?.planning_focus || []).map((row) => (
                  <div key={row.area} className="border border-border px-3 py-2">
                    <div className="text-sm font-medium">{row.area}</div>
                    <div className="text-xs text-muted-foreground mt-1">{row.reason}</div>
                    <div className="text-[11px] mt-1">{row.suggestion}</div>
                    <div className="text-[10px] mono uppercase text-muted-foreground mt-1">
                      High {row.high_count} · Medium {row.medium_count ?? 0} · Repeat {row.repeat_count ?? 0}
                      {(row.periods || []).length ? ` · ${(row.periods || []).join(" · ")}` : ""}
                    </div>
                  </div>
                ))}
                {!(insights?.planning_focus || []).length && (
                  <p className="text-sm text-muted-foreground py-6 text-center">
                    Planning signals appear once prior reports are in the archive.
                  </p>
                )}
                <SecondaryButton as={Link} to="/operations/ia-scope" className="w-full justify-center">
                  <BookOpen size={14} /> Open IA Scope Pack with this context
                </SecondaryButton>
              </div>
            </Card>
          </div>

          <Card className="p-4 space-y-3">
            <CardHeader
              eyebrow="Library"
              title="Maintained prior reports"
              right={
                <select
                  className="border border-border bg-background px-2 py-1 text-xs"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                >
                  <option value="active">Active</option>
                  <option value="archived">Archived</option>
                  <option value="all">All</option>
                </select>
              }
            />
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                    <th className="text-left py-2">Period</th>
                    <th className="text-left py-2">Entity</th>
                    <th className="text-left py-2">File</th>
                    <th className="text-right py-2">Findings</th>
                    <th className="text-right py-2">High</th>
                    <th className="text-left py-2 pl-2">Status</th>
                    <th className="text-right py-2"> </th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((row) => (
                    <tr
                      key={row.id}
                      className={`border-b border-border/60 cursor-pointer ${selected?.id === row.id ? "bg-secondary/40" : "hover:bg-secondary/20"}`}
                      onClick={() => openReport(row.id)}
                    >
                      <td className="py-2 pr-2">{row.period || "—"}</td>
                      <td className="py-2 pr-2">{row.entity || "—"}</td>
                      <td className="py-2 pr-2 text-xs text-muted-foreground">{row.source_filename}</td>
                      <td className="py-2 text-right mono">{row.finding_count}</td>
                      <td className="py-2 text-right mono">{row.rating_counts?.High ?? 0}</td>
                      <td className="py-2 pl-2 text-xs">{row.status}</td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          className="text-muted-foreground hover:text-ink"
                          onClick={(e) => {
                            e.stopPropagation();
                            remove(row.id);
                          }}
                          aria-label="Delete prior report"
                        >
                          <Trash2 size={14} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!items.length && (
                    <tr>
                      <td colSpan={7} className="py-8 text-center text-muted-foreground text-sm">
                        No prior reports yet. Upload a PDF such as Sample 1 — Previous CMDCL Q3&apos;26 Internal Audit Report.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {selected && (
            <Card className="p-4 space-y-4">
              <CardHeader eyebrow={selected.id} title="Maintain report" />
              {selected.parse_note ? (
                <p className="text-sm text-muted-foreground">{selected.parse_note}</p>
              ) : null}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {[
                  ["title", "Title"],
                  ["entity", "Entity"],
                  ["unit", "Business unit"],
                  ["period", "Period"],
                  ["fy", "FY"],
                  ["location", "Location"],
                ].map(([key, label]) => (
                  <label key={key} className="text-[10px] mono uppercase text-muted-foreground">
                    {label}
                    <input
                      className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm normal-case"
                      value={edit[key] || ""}
                      onChange={(e) => setField(key, e.target.value)}
                    />
                  </label>
                ))}
                <label className="text-[10px] mono uppercase text-muted-foreground">
                  Status
                  <select
                    className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm"
                    value={edit.status}
                    onChange={(e) => setField("status", e.target.value)}
                  >
                    <option value="active">Active</option>
                    <option value="archived">Archived</option>
                  </select>
                </label>
                <label className="text-[10px] mono uppercase text-muted-foreground md:col-span-2">
                  Notes
                  <input
                    className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm normal-case"
                    value={edit.notes || ""}
                    onChange={(e) => setField("notes", e.target.value)}
                  />
                </label>
              </div>
              <div className="flex flex-wrap gap-2">
                <PrimaryButton type="button" disabled={saving} onClick={save}>
                  <Save size={14} /> {saving ? "Saving…" : "Save"}
                </PrimaryButton>
                <SecondaryButton
                  type="button"
                  onClick={() => {
                    setField("status", edit.status === "archived" ? "active" : "archived");
                  }}
                >
                  <Archive size={14} /> {edit.status === "archived" ? "Mark active" : "Mark archived"}
                </SecondaryButton>
              </div>
              <div className="overflow-x-auto max-h-[20rem]">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                      <th className="text-left py-1">#</th>
                      <th className="text-left py-1">Area</th>
                      <th className="text-left py-1">Rating</th>
                      <th className="text-left py-1">Finding</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(selected.findings || []).slice(0, 80).map((f) => (
                      <tr key={f.id} className="border-b border-border/50 align-top">
                        <td className="py-1 pr-2 mono">{f.sr_no}</td>
                        <td className="py-1 pr-2">{f.area}</td>
                        <td className="py-1 pr-2">{f.risk_rating || "—"}</td>
                        <td className="py-1">{f.title}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
