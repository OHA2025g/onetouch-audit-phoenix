import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, apiErrorMessage, downloadExport } from "@/lib/api";
import { Card, CardHeader, PageHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import AuditObservationReportView from "@/components/AuditObservationReportView";
import { StatusBanner } from "@/components/kit";
import { Loading } from "@/components/Loading";
import OpsWorkflowSteps from "@/components/OpsWorkflowSteps";
import { toast } from "sonner";
import {
  Upload, FileText, AlertTriangle, Download, History, ChevronDown, ChevronRight,
  RefreshCw, ShieldCheck, FileSearch, Trash2, Layers, Bell, Link2,
} from "lucide-react";
import { cn } from "@/lib/utils";

function verificationTone(status) {
  switch (status) {
    case "verified": return "good";
    case "partial": return "warn";
    case "failed": return "crit";
    default: return "ink";
  }
}

export default function AuditObservationManagement() {
  const [searchParams] = useSearchParams();
  const queryReportId = (searchParams.get("reportId") || "").trim();
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reparsing, setReparsing] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [showLibrary, setShowLibrary] = useState(false);
  const [deletingId, setDeletingId] = useState("");
  const [closure, setClosure] = useState(null);
  const [runningReminders, setRunningReminders] = useState(false);
  const fileRef = useRef(null);
  const ensuredRef = useRef(false);

  const loadList = useCallback(async () => {
    const { data } = await api.get("/audit-observations");
    return data.items || [];
  }, []);

  const loadClosure = useCallback(async () => {
    try {
      const { data } = await api.get("/audit-observations/closure-tracker");
      setClosure(data);
    } catch {
      /* optional surface */
    }
  }, []);

  const loadReport = useCallback(async (id) => {
    if (!id) {
      setReport(null);
      return null;
    }
    const { data } = await api.get(`/audit-observations/${id}`);
    setReport(data);
    setSelectedId(id);
    return data;
  }, []);

  const refreshAll = useCallback(async (preferId) => {
    setLoading(true);
    try {
      const list = await loadList();
      setItems(list);
      await loadClosure();
      const cmdcl = list.find((x) => (x.entity || "").includes("Classic Mall") || x.seed_key || (x.source_filename || "").includes("CMDCL"));
      const id = preferId || queryReportId || selectedId || cmdcl?.id || list[0]?.id;
      if (id) await loadReport(id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load reports"));
    } finally {
      setLoading(false);
    }
  }, [loadList, loadReport, loadClosure, selectedId, queryReportId]);

  useEffect(() => {
    (async () => {
      try {
        if (!ensuredRef.current) {
          ensuredRef.current = true;
          try {
            await api.post("/audit-observations/ensure/cmdcl-sample");
          } catch {
            /* seed optional if already exists or file missing */
          }
        }
        await refreshAll();
      } catch (e) {
        toast.error(apiErrorMessage(e, "Failed to initialize"));
        setLoading(false);
      }
    })();
  }, [refreshAll]);

  const onUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post("/audit-observations/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success("Report converted to editable webpage");
      await refreshAll(data.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const reparseReport = async () => {
    if (!report?.id) return;
    setReparsing(true);
    try {
      const { data } = await api.post(`/audit-observations/${report.id}/reparse`, {
        change_note: "Re-converted PDF to editable webpage",
      });
      setReport(data);
      await loadList().then(setItems);
      toast.success(`Re-converted · ${data.observations?.length || 0} observations`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Re-convert failed"));
    } finally {
      setReparsing(false);
    }
  };

  const saveObservation = async (observationId, patch) => {
    if (!report?.id) return;
    setSaving(true);
    try {
      const { data } = await api.patch(
        `/audit-observations/${report.id}/observations/${observationId}`,
        patch,
      );
      setReport(data);
      const list = await loadList();
      setItems(list);
      toast.success(`Saved · version ${data.version}`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const saveMeta = async (patch) => {
    if (!report?.id) return;
    setSaving(true);
    try {
      const { data } = await api.patch(`/audit-observations/${report.id}`, patch);
      setReport(data);
      const list = await loadList();
      setItems(list);
      toast.success(`Cover updated · version ${data.version}`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const saveSection = async (sectionId, content, changeNote = "", tables = undefined) => {
    if (!report?.id) return;
    setSaving(true);
    try {
      const payload = { content, change_note: changeNote };
      if (tables !== undefined) payload.tables = tables;
      const { data } = await api.patch(
        `/audit-observations/${report.id}/sections/${sectionId}`,
        payload,
      );
      setReport(data);
      const list = await loadList();
      setItems(list);
      toast.success(`Section saved · version ${data.version}`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Section save failed"));
    } finally {
      setSaving(false);
    }
  };

  const deleteReport = async (item) => {
    if (!item?.id) return;
    const label = item.entity || item.title || item.source_filename || item.id;
    if (!window.confirm(`Delete report “${label}”? This cannot be undone.`)) return;
    setDeletingId(item.id);
    try {
      await api.delete(`/audit-observations/${item.id}`);
      const list = await loadList();
      setItems(list);
      if (selectedId === item.id || report?.id === item.id) {
        setSelectedId("");
        setReport(null);
        if (list.length) {
          await loadReport(list[0].id);
        } else {
          ensuredRef.current = false;
        }
      }
      toast.success("Report deleted");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Delete failed"));
    } finally {
      setDeletingId("");
    }
  };

  const verification = report?.verification || {};
  const versions = useMemo(() => [...(report?.versions || [])].reverse(), [report]);
  const isCmdcl = (report?.entity || "").includes("Classic Mall") || (report?.source_filename || "").includes("CMDCL");

  const runClosureReminders = async () => {
    setRunningReminders(true);
    try {
      const { data } = await api.post("/audit-observations/closure-reminders/run");
      toast.success(data.message || `Reminders: ${data.sent_count || 0} sent`);
      await loadClosure();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Reminder run failed"));
    } finally {
      setRunningReminders(false);
    }
  };

  return (
    <div className="space-y-6 fade-up" data-testid="audit-observation-management">
      <PageHeader
        eyebrow="Operational Work · Audit pipeline"
        title="Audit Observation Management"
        subtitle="Upload Sample-5 Internal Audit reports, verify findings, then edit sections in place."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton type="button" onClick={() => refreshAll()}>
              <RefreshCw size={12} /> Refresh
            </SecondaryButton>
            {report?.id && (
              <PrimaryButton
                as={Link}
                to={`/operations/edit-audit-report?reportId=${encodeURIComponent(report.id)}`}
                data-testid="aom-edit-sections"
              >
                <Layers size={12} /> Edit sections
              </PrimaryButton>
            )}
            {report?.id && (
              <SecondaryButton type="button" onClick={reparseReport} disabled={reparsing}>
                <FileSearch size={12} /> {reparsing ? "Converting…" : "Re-convert from PDF"}
              </SecondaryButton>
            )}
            <SecondaryButton type="button" onClick={() => setShowLibrary((v) => !v)}>
              <FileText size={12} /> {showLibrary ? "Hide library" : "Report library"}
            </SecondaryButton>
            <PrimaryButton type="button" onClick={() => fileRef.current?.click()} disabled={uploading}>
              <Upload size={12} /> {uploading ? "Uploading…" : "Upload PDF"}
            </PrimaryButton>
            <input ref={fileRef} type="file" accept=".pdf,application/pdf" className="hidden" onChange={(e) => onUpload(e.target.files?.[0])} />
          </div>
        }
      />
      <OpsWorkflowSteps active="/operations/audit-observations" />
      {report?.id ? (
        <StatusBanner tone="info" title="Editing report">
          Use Edit sections to open Background through Observations for {report.entity || report.title || report.id}.
        </StatusBanner>
      ) : null}

      <p className="text-sm text-muted-foreground max-w-3xl leading-relaxed">
        The CMDCL Sample 5 Internal Audit Report is auto-converted into an <strong>editable webpage</strong> with
        Background, Observation, Root Cause, Implication/Risk, and Recommendation for each finding. Edit inline —
        every save is versioned.
      </p>

      {closure && (
        <Card className="p-4 space-y-3" data-testid="aom-closure-tracker">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="text-[10px] mono uppercase text-muted-foreground">Closure tracker</div>
              <div className="text-sm font-medium">Pending responses & overdue action plans</div>
            </div>
            <SecondaryButton type="button" onClick={runClosureReminders} disabled={runningReminders}>
              <Bell size={12} /> {runningReminders ? "Running…" : "Run reminders"}
            </SecondaryButton>
          </div>
          <div className="flex flex-wrap gap-2">
            <KpiTile
              label="Pending MR"
              value={String(closure.pending_management_responses ?? 0)}
              tone="warn"
            />
            <KpiTile
              label="Overdue plans"
              value={String(closure.overdue_action_plans ?? 0)}
              tone={(closure.overdue_action_plans || 0) > 0 ? "crit" : "good"}
            />
            <KpiTile
              label="Open plans"
              value={String(closure.open_action_plans ?? 0)}
              tone="ink"
            />
            <KpiTile
              label="Linked tasks"
              value={String(closure.linked_tasks ?? 0)}
              tone="info"
            />
          </div>
          {closure.last_reminder && (
            <div className="text-[11px] text-muted-foreground">
              Last reminder: {closure.last_reminder.reminder_kind || "—"} ·{" "}
              {closure.last_reminder.created_at
                ? new Date(closure.last_reminder.created_at).toLocaleString()
                : "—"}
              {closure.last_reminder.observation_id
                ? ` · ${closure.last_reminder.observation_id}`
                : ""}
            </div>
          )}
          {(closure.overdue_samples || []).length > 0 && (
            <div className="divide-y divide-border border border-border rounded">
              {(closure.overdue_samples || []).slice(0, 5).map((row) => (
                <div key={row.observation_id} className="px-3 py-2 flex flex-wrap items-center gap-2 text-sm">
                  <AlertTriangle size={12} className="text-red-600 shrink-0" />
                  <span className="font-medium truncate">{row.title}</span>
                  <span className="text-[10px] mono text-muted-foreground">due {row.target_date}</span>
                  {row.action_task_id && (
                    <Link to={`/tasks/${row.action_task_id}`} className="mono text-[10px] text-primary inline-flex items-center gap-1">
                      <Link2 size={10} /> {row.action_task_id}
                    </Link>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {showLibrary && (
        <Card className="p-0 overflow-hidden">
          <CardHeader eyebrow="Library" title="Uploaded reports" right={<span className="text-[10px] mono">{items.length}</span>} />
          <div className="max-h-48 overflow-y-auto divide-y divide-border">
            {items.map((item) => (
              <div
                key={item.id}
                className={cn(
                  "flex items-center gap-2 px-2 py-1.5 hover:bg-secondary/40",
                  selectedId === item.id && "bg-secondary/60",
                )}
              >
                <button
                  type="button"
                  onClick={() => { loadReport(item.id); setShowLibrary(false); }}
                  className="flex-1 min-w-0 text-left px-2 py-1 text-sm"
                >
                  <span className="font-medium truncate block">{item.entity || item.title}</span>
                  <span className="text-[10px] mono text-muted-foreground">v{item.version}</span>
                </button>
                <SecondaryButton
                  type="button"
                  onClick={(e) => { e.stopPropagation(); deleteReport(item); }}
                  disabled={deletingId === item.id}
                  className="shrink-0 text-rose-700 hover:text-rose-800"
                  title="Delete report"
                  aria-label={`Delete ${item.entity || item.title || "report"}`}
                >
                  <Trash2 size={12} /> {deletingId === item.id ? "…" : "Delete"}
                </SecondaryButton>
              </div>
            ))}
            {!items.length && (
              <div className="px-4 py-6 text-sm text-muted-foreground text-center">No uploaded reports</div>
            )}
          </div>
        </Card>
      )}

      {loading && !report ? (
        <Loading />
      ) : !report ? (
        <Card className="p-10 text-center space-y-3">
          <ShieldCheck className="w-10 h-10 mx-auto text-muted-foreground" />
          <p className="text-sm text-muted-foreground">Loading CMDCL sample report…</p>
        </Card>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              <KpiTile label="Report" value={isCmdcl ? "CMDCL PMCC" : (report.entity || "IA Report").slice(0, 18)} tone="info" sub={report.period || ""} />
              <KpiTile label="Verification" value={(verification.status || "—").toUpperCase()} tone={verificationTone(verification.status)} />
              <KpiTile label="Observations" value={String(report.observations?.length || 0)} tone="ink" sub={`${verification.complete_count ?? 0} complete`} />
              <KpiTile label="Version" value={`v${report.version}`} tone="ink" />
            </div>
            <div className="flex flex-wrap gap-2">
              <SecondaryButton
                type="button"
                onClick={() => downloadExport(`/audit-observations/${report.id}/download`, report.source_filename || "audit-report.pdf")}
                disabled={!report.has_source_file}
              >
                <Download size={12} /> Original PDF
              </SecondaryButton>
              <SecondaryButton
                type="button"
                onClick={() => downloadExport(`/audit-observations/${report.id}/export`, `${report.id}-observations.txt`)}
              >
                <Download size={12} /> Export
              </SecondaryButton>
            </div>
          </div>

          {(verification.issues || []).length > 0 && (
            <div className="border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-950 flex gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <div>{(verification.issues || []).join(" ")} Use Edit on each observation to complete missing fields.</div>
            </div>
          )}

          <AuditObservationReportView
            report={report}
            onSaveObservation={saveObservation}
            onSaveMeta={saveMeta}
            onSaveSection={saveSection}
            saving={saving}
          />

          <Card className="p-0 overflow-hidden">
            <button
              type="button"
              onClick={() => setShowVersions((v) => !v)}
              className="w-full flex items-center justify-between px-4 py-3 hover:bg-secondary/30"
            >
              <div className="flex items-center gap-2">
                <History className="w-4 h-4" />
                <span className="text-sm font-medium">Version history ({versions.length})</span>
              </div>
              {showVersions ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </button>
            {showVersions && (
              <div className="border-t border-border max-h-56 overflow-y-auto divide-y divide-border text-sm">
                {versions.map((ver) => (
                  <div key={ver.version} className="px-4 py-3">
                    <div className="mono text-xs font-medium">v{ver.version} · {ver.by}</div>
                    <div className="text-xs text-muted-foreground">{ver.at}</div>
                    <div className="mt-1">{ver.summary}</div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
