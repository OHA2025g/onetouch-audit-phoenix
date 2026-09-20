import React, { useCallback, useEffect, useMemo, useState } from "react";
import { api, apiErrorMessage, downloadExport, fmtNum } from "@/lib/api";
import { SectionHeader, Card, CardHeader, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import {
  Upload, FileSpreadsheet, CheckCircle2, XCircle, ArrowRight, ArrowLeft,
  Database, ClipboardCheck, FileSearch, Rocket, Save, History, Pencil, ListChecks,
  Paperclip, Download, Trash2, Bell, Mail, LayoutDashboard, BookOpen,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import IaScopeSubmissionDashboard from "@/components/IaScopeSubmissionDashboard";

const STEPS = [
  { id: 1, label: "Upload", icon: Upload },
  { id: 2, label: "Mapping", icon: FileSearch },
  { id: 3, label: "Preview", icon: ClipboardCheck },
  { id: 4, label: "Commit", icon: Database },
];

const SHEET_TABS = [
  { id: "entities", label: "List of Entities", kind: "entities" },
  { id: "tbd", label: "TBD with VP", kind: "tbd" },
  { id: "audit_scope", label: "Audit Scope", kind: "audit_scope" },
  { id: "revenue", label: "Revenue", kind: "process", area: "revenue" },
  { id: "other_operating_income", label: "Other Operating Income", kind: "process", area: "other_operating_income" },
  { id: "expenses", label: "Expenses", kind: "process", area: "expenses" },
  { id: "cash_bank", label: "Cash & Bank", kind: "process", area: "cash_bank" },
  { id: "statutory", label: "Statutory Compliances", kind: "process", area: "statutory" },
  { id: "book_closure", label: "Book Closure", kind: "process", area: "book_closure" },
  { id: "fixed_assets", label: "Fixed Assets & CWIP", kind: "process", area: "fixed_assets" },
];

const PROCESS_WITH_Q = new Set(["revenue", "other_operating_income", "expenses"]);

const PAGE_SECTIONS = [
  { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { id: "pack", label: "IA Scope Pack", icon: BookOpen },
];

const DEFAULT_DR_STATUSES = [
  { id: "", label: "—" },
  { id: "Pending", label: "Pending" },
  { id: "Received", label: "Received" },
  { id: "Partially Received", label: "Partially Received" },
  { id: "Not Applicable", label: "Not Applicable" },
];

function DataRequirementModal({
  open,
  onOpenChange,
  packId,
  sessionId,
  scopeRowIndex,
  scopeSrNo,
  scopeLabel,
  teamLeadName,
  teamMembers,
  readOnly,
  onScopeReminderEmailsChange,
  scopeReminderEmails,
}) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploadingSr, setUploadingSr] = useState(null);
  const [reminding, setReminding] = useState(false);
  const [rows, setRows] = useState([]);
  const [statuses, setStatuses] = useState(DEFAULT_DR_STATUSES);
  const [meta, setMeta] = useState(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [overrideEmails, setOverrideEmails] = useState("");
  const [packOverrideEmails, setPackOverrideEmails] = useState("");
  const [scopeEmails, setScopeEmails] = useState("");
  const [lastReminder, setLastReminder] = useState(null);

  const canPersist = Boolean(packId || sessionId);
  const memberOptions = useMemo(
    () => [
      { id: "", label: "— Unassigned —" },
      ...(teamMembers || []).map((u) => ({
        id: u.id,
        label: `${u.name}${u.role ? ` · ${u.role}` : ""}`,
        name: u.name,
      })),
    ],
    [teamMembers],
  );

  const applyPayload = (data) => {
    setRows(data?.rows || []);
    setStatuses(data?.statuses?.length ? data.statuses : DEFAULT_DR_STATUSES);
    setMeta(data);
  };

  useEffect(() => {
    if (!open) return;
    setScopeEmails((scopeReminderEmails || []).join(", "));
  }, [open, scopeReminderEmails]);

  useEffect(() => {
    if (!open || scopeRowIndex == null || !canPersist) return;
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const params = new URLSearchParams({
          scope_row_index: String(scopeRowIndex),
          scope_sr_no: scopeSrNo || "",
          scope_label: scopeLabel || "",
        });
        if (packId) params.set("pack_id", packId);
        if (sessionId) params.set("session_id", sessionId);
        const r = await api.get(`/ia-scope/data-requirements?${params.toString()}`);
        if (cancelled) return;
        applyPayload(r.data);

        if (packId) {
          const [pendingRes, remRes] = await Promise.all([
            api.get(`/ia-scope/data-requirements/pending?pack_id=${encodeURIComponent(packId)}&scope_row_index=${scopeRowIndex}`),
            api.get(`/ia-scope/data-requirements/reminders?pack_id=${encodeURIComponent(packId)}&limit=1`),
          ]);
          if (cancelled) return;
          setPendingCount(pendingRes.data?.pending_count || 0);
          setPackOverrideEmails((pendingRes.data?.reminder_override_emails || []).join(", "));
          setLastReminder((remRes.data?.reminders || [])[0] || null);
        }
      } catch (e) {
        if (!cancelled) toast.error(apiErrorMessage(e) || "Failed to load data requirements");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [open, packId, sessionId, scopeRowIndex, scopeSrNo, scopeLabel, canPersist]);

  const setCell = (idx, patch) => {
    setRows((prev) => prev.map((row, i) => (i === idx ? { ...row, ...patch } : row)));
  };

  const assignMember = (idx, userId) => {
    const user = (teamMembers || []).find((u) => u.id === userId);
    setCell(idx, {
      team_member_id: userId || "",
      team_member_name: user?.name || "",
    });
  };

  const parseEmails = (text) => (text || "")
    .split(/[,;\n]+/)
    .map((e) => e.trim())
    .filter((e) => e.includes("@"));

  const handleSendReminders = async () => {
    if (!packId || readOnly) return;
    setReminding(true);
    try {
      const scopeList = parseEmails(scopeEmails);
      if (onScopeReminderEmailsChange) onScopeReminderEmailsChange(scopeList);
      const r = await api.post("/ia-scope/data-requirements/reminders", {
        pack_id: packId,
        scope_row_index: scopeRowIndex,
        override_emails: parseEmails(overrideEmails),
        reminder_override_emails: parseEmails(packOverrideEmails),
      });
      setLastReminder({
        created_at: new Date().toISOString(),
        pending_count: r.data?.pending_count,
        delivered_count: r.data?.delivered_count,
        queued_count: r.data?.queued_count,
        message: r.data?.message,
      });
      setPendingCount(r.data?.pending_count ?? pendingCount);
      toast.success(r.data?.message || "Reminders processed");
    } catch (e) {
      toast.error(apiErrorMessage(e) || "Failed to send reminders");
    } finally {
      setReminding(false);
    }
  };

  const handleSave = async () => {
    if (!canPersist || readOnly) return;
    setSaving(true);
    try {
      if (onScopeReminderEmailsChange) {
        onScopeReminderEmailsChange(parseEmails(scopeEmails));
      }
      const r = await api.put("/ia-scope/data-requirements", {
        pack_id: packId || undefined,
        session_id: sessionId || undefined,
        scope_row_index: scopeRowIndex,
        scope_sr_no: scopeSrNo || "",
        scope_label: scopeLabel || "",
        responses: rows.map((row) => ({
          sr_no: row.sr_no,
          date_of_request: row.date_of_request || "",
          date_of_receipt: row.date_of_receipt || "",
          status: row.status || "",
          remarks: row.remarks || "",
          team_member_id: row.team_member_id || "",
          team_member_name: row.team_member_name || "",
          attachments: row.attachments || [],
        })),
      });
      applyPayload(r.data);
      toast.success("Data requirements saved");
      onOpenChange(false);
    } catch (e) {
      toast.error(apiErrorMessage(e) || "Failed to save data requirements");
    } finally {
      setSaving(false);
    }
  };

  const handleUpload = async (row, file) => {
    if (!file || !canPersist || readOnly) return;
    setUploadingSr(row.sr_no);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("scope_row_index", String(scopeRowIndex));
      form.append("sr_no", String(row.sr_no));
      form.append("scope_sr_no", scopeSrNo || "");
      form.append("scope_label", scopeLabel || "");
      form.append("question_id", row.question_id || "");
      if (packId) form.append("pack_id", packId);
      if (sessionId) form.append("session_id", sessionId);
      const r = await api.post("/ia-scope/data-requirements/files", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      applyPayload(r.data);
      toast.success(`Uploaded ${file.name}`);
    } catch (e) {
      toast.error(apiErrorMessage(e) || "Upload failed");
    } finally {
      setUploadingSr(null);
    }
  };

  const handleDownload = async (att) => {
    try {
      await downloadExport(
        `/ia-scope/data-requirements/files/${att.id}/download`,
        att.name || "attachment.bin",
      );
    } catch (e) {
      toast.error(apiErrorMessage(e) || e?.message || "Download failed");
    }
  };

  const handleDeleteFile = async (att) => {
    if (readOnly) return;
    try {
      await api.delete(`/ia-scope/data-requirements/files/${att.id}`);
      setRows((prev) => prev.map((row) => ({
        ...row,
        attachments: (row.attachments || []).filter((a) => a.id !== att.id),
      })));
      toast.success("Document removed");
    } catch (e) {
      toast.error(apiErrorMessage(e) || "Failed to remove document");
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[96vw] w-[1200px] max-h-[90vh] overflow-hidden flex flex-col p-0 gap-0">
        <DialogHeader className="px-5 pt-5 pb-3 border-b border-border shrink-0">
          <DialogTitle className="text-base">Data Requirement</DialogTitle>
          <DialogDescription className="text-xs">
            Preliminary requirement list for scope row {scopeSrNo || scopeRowIndex + 1}
            {scopeLabel ? ` — ${scopeLabel}` : ""}.
            {teamLeadName ? ` Team Lead: ${teamLeadName}.` : " Assign a Team Lead on the Audit Scope row."}
            {" "}Assign each requirement to a team member.
          </DialogDescription>
        </DialogHeader>

        <div className="px-5 py-2 text-[11px] mono text-muted-foreground border-b border-border shrink-0 flex gap-4 flex-wrap">
          <span>{meta?.question_count ?? rows.length} questions</span>
          <span>{meta?.answered_count ?? 0} with responses</span>
          <span>
            {rows.reduce((n, r) => n + ((r.attachments || []).length), 0)} documents
          </span>
          <span>
            {rows.filter((r) => r.team_member_id).length} assigned to team members
          </span>
          <span className={pendingCount ? "text-amber-700" : ""}>
            {pendingCount} pending submissions
          </span>
          {teamLeadName && <span className="text-foreground">Team Lead · {teamLeadName}</span>}
          {meta?.updated_at && <span>Last saved {new Date(meta.updated_at).toLocaleString()}</span>}
          {!canPersist && <span className="text-crit">Save context missing — open a pack or upload session first</span>}
        </div>

        {packId && (
          <div className="px-5 py-3 border-b border-border bg-secondary/20 shrink-0 space-y-2">
            <div className="flex items-center gap-2 text-xs font-medium">
              <Bell className="w-3.5 h-3.5" />
              Automated reminders — team members, Team Lead, and managers
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              <label className="text-[10px] mono uppercase text-muted-foreground block">
                Pack override emails (CC)
                <input
                  type="text"
                  disabled={readOnly}
                  value={packOverrideEmails}
                  onChange={(e) => setPackOverrideEmails(e.target.value)}
                  placeholder="manager@company.com, spoce@company.com"
                  className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-xs normal-case tracking-normal"
                />
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground block">
                Scope uploaded emails
                <input
                  type="text"
                  disabled={readOnly}
                  value={scopeEmails}
                  onChange={(e) => setScopeEmails(e.target.value)}
                  placeholder="extra.auditee@company.com"
                  className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-xs normal-case tracking-normal"
                />
              </label>
            </div>
            <label className="text-[10px] mono uppercase text-muted-foreground block">
              One-time additional emails for this send
              <input
                type="text"
                disabled={readOnly}
                value={overrideEmails}
                onChange={(e) => setOverrideEmails(e.target.value)}
                placeholder="optional@company.com"
                className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-xs normal-case tracking-normal"
              />
            </label>
            <div className="flex flex-wrap items-center gap-3">
              {!readOnly && (
                <button
                  type="button"
                  disabled={reminding || !packId}
                  onClick={handleSendReminders}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-[10px] mono uppercase bg-primary text-primary-foreground disabled:opacity-40"
                >
                  <Mail className="w-3 h-3" />
                  {reminding ? "Sending…" : "Send pending reminders"}
                </button>
              )}
              <span className="text-[10px] text-muted-foreground">
                Recipients resolve from assigned team member credentials, Team Lead, Group IA Head / Department Head, plus any emails above.
                Without SMTP, reminders are queued and logged.
              </span>
            </div>
            {lastReminder && (
              <div className="text-[10px] mono text-muted-foreground">
                Last run: {lastReminder.created_at ? new Date(lastReminder.created_at).toLocaleString() : "—"}
                {" · "}pending {lastReminder.pending_count ?? "—"}
                {" · "}delivered {lastReminder.delivered_count ?? 0}
                {" · "}queued {lastReminder.queued_count ?? 0}
                {lastReminder.message ? ` — ${lastReminder.message}` : ""}
              </div>
            )}
          </div>
        )}

        <div className="flex-1 overflow-auto px-3 py-2 min-h-0">
          {loading ? (
            <div className="py-10"><Loading /></div>
          ) : (
            <table className="tbl w-full text-sm">
              <thead className="sticky top-0 bg-background z-10">
                <tr>
                  <th className="w-12 text-left">Sr</th>
                  <th className="w-32 text-left">Area</th>
                  <th className="text-left">Particulars</th>
                  <th className="w-28 text-left">Relevant period</th>
                  <th className="w-36 text-left">Team member</th>
                  <th className="w-28 text-left">Date of request</th>
                  <th className="w-28 text-left">Date of receipt</th>
                  <th className="w-32 text-left">Status</th>
                  <th className="w-32 text-left">Remarks</th>
                  <th className="w-44 text-left">Documents</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row, idx) => (
                  <tr key={row.question_id || row.sr_no || idx}>
                    <td className="align-top mono text-xs">{row.sr_no}</td>
                    <td className="align-top text-xs">{row.area}</td>
                    <td className="align-top text-xs leading-snug">{row.particulars}</td>
                    <td className="align-top text-xs">{row.relevant_period}</td>
                    <td className="align-top">
                      {readOnly ? (
                        <div className="text-xs">
                          <div className="font-medium">{row.team_member_name || "—"}</div>
                          {!row.team_member_name && (
                            <div className="text-[10px] text-muted-foreground mono">Unassigned</div>
                          )}
                        </div>
                      ) : (
                        <div>
                          <select
                            value={row.team_member_id || ""}
                            onChange={(e) => assignMember(idx, e.target.value)}
                            className="w-full min-w-[140px] border border-border bg-background px-1.5 py-1 text-xs"
                          >
                            {memberOptions.map((o) => (
                              <option key={o.id || "blank"} value={o.id}>{o.label}</option>
                            ))}
                          </select>
                          {row.team_member_name && (
                            <div className="text-[10px] text-muted-foreground mt-0.5 truncate" title={row.team_member_name}>
                              {row.team_member_name}
                            </div>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="align-top">
                      <input
                        type="date"
                        disabled={readOnly}
                        value={row.date_of_request || ""}
                        onChange={(e) => setCell(idx, { date_of_request: e.target.value })}
                        className="w-full border border-border bg-background px-1.5 py-1 text-xs disabled:opacity-60"
                      />
                    </td>
                    <td className="align-top">
                      <input
                        type="date"
                        disabled={readOnly}
                        value={row.date_of_receipt || ""}
                        onChange={(e) => setCell(idx, { date_of_receipt: e.target.value })}
                        className="w-full border border-border bg-background px-1.5 py-1 text-xs disabled:opacity-60"
                      />
                    </td>
                    <td className="align-top">
                      <select
                        disabled={readOnly}
                        value={row.status || ""}
                        onChange={(e) => setCell(idx, { status: e.target.value })}
                        className="w-full border border-border bg-background px-1.5 py-1 text-xs disabled:opacity-60"
                      >
                        {statuses.map((s) => (
                          <option key={s.id || "blank"} value={s.id}>{s.label}</option>
                        ))}
                      </select>
                    </td>
                    <td className="align-top">
                      <textarea
                        disabled={readOnly}
                        value={row.remarks || ""}
                        onChange={(e) => setCell(idx, { remarks: e.target.value })}
                        rows={2}
                        className="w-full border border-border bg-background px-1.5 py-1 text-xs resize-y min-h-[40px] disabled:opacity-60"
                      />
                    </td>
                    <td className="align-top">
                      <div className="space-y-1.5 min-w-[160px]">
                        {(row.attachments || []).map((att) => (
                          <div key={att.id} className="flex items-start gap-1 text-[10px] border border-border px-1.5 py-1 bg-secondary/20">
                            <Paperclip className="w-3 h-3 mt-0.5 shrink-0 text-muted-foreground" />
                            <div className="flex-1 min-w-0">
                              <button
                                type="button"
                                onClick={() => handleDownload(att)}
                                className="text-left text-primary hover:underline truncate block w-full"
                                title={att.name}
                              >
                                {att.name}
                              </button>
                              <div className="text-muted-foreground mono">
                                {att.uploaded_by ? `${att.uploaded_by} · ` : ""}
                                {att.size ? `${Math.max(1, Math.round(att.size / 1024))} KB` : ""}
                              </div>
                            </div>
                            <button
                              type="button"
                              onClick={() => handleDownload(att)}
                              className="p-0.5 text-muted-foreground hover:text-primary"
                              title="Download"
                            >
                              <Download className="w-3 h-3" />
                            </button>
                            {!readOnly && (
                              <button
                                type="button"
                                onClick={() => handleDeleteFile(att)}
                                className="p-0.5 text-muted-foreground hover:text-crit"
                                title="Remove"
                              >
                                <Trash2 className="w-3 h-3" />
                              </button>
                            )}
                          </div>
                        ))}
                        {!readOnly && (
                          <label className={cn(
                            "inline-flex items-center gap-1 px-2 py-1 text-[10px] mono uppercase border border-border cursor-pointer hover:bg-secondary/60",
                            uploadingSr === row.sr_no && "opacity-50 pointer-events-none",
                            !canPersist && "opacity-40 pointer-events-none",
                          )}>
                            <Upload className="w-3 h-3" />
                            {uploadingSr === row.sr_no ? "Uploading…" : "Upload"}
                            <input
                              type="file"
                              className="hidden"
                              disabled={!canPersist || uploadingSr === row.sr_no}
                              onChange={(e) => {
                                const f = e.target.files?.[0];
                                if (f) handleUpload(row, f);
                                e.target.value = "";
                              }}
                            />
                          </label>
                        )}
                        {readOnly && !(row.attachments || []).length && (
                          <span className="text-[10px] text-muted-foreground">No documents</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {!rows.length && (
                  <tr>
                    <td colSpan={10} className="text-muted-foreground text-sm px-3 py-6 text-center">
                      No data requirement questions found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </div>

        <DialogFooter className="px-5 py-3 border-t border-border shrink-0">
          <button
            type="button"
            onClick={() => onOpenChange(false)}
            className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
          >
            Close
          </button>
          {!readOnly && (
            <button
              type="button"
              disabled={saving || loading || !canPersist}
              onClick={handleSave}
              className="px-4 py-1.5 text-xs mono uppercase bg-primary text-primary-foreground disabled:opacity-40"
            >
              {saving ? "Saving…" : "Save responses"}
            </button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function StepBar({ step }) {
  return (
    <div className="flex items-center gap-2 mb-6 flex-wrap">
      {STEPS.map((s, i) => {
        const Icon = s.icon;
        const active = step === s.id;
        const done = step > s.id;
        return (
          <React.Fragment key={s.id}>
            <div className={cn(
              "flex items-center gap-2 px-3 py-2 border text-sm",
              active && "border-primary bg-primary text-primary-foreground",
              done && "border-emerald-500 bg-emerald-50 text-emerald-800",
              !active && !done && "border-border text-muted-foreground",
            )}>
              {done ? <CheckCircle2 className="w-4 h-4" /> : <Icon className="w-4 h-4" />}
              <span className="mono text-[11px] uppercase tracking-wider">{s.label}</span>
            </div>
            {i < STEPS.length - 1 && <ArrowRight className="w-4 h-4 text-muted-foreground/50 shrink-0" />}
          </React.Fragment>
        );
      })}
    </div>
  );
}

function EditableCell({ value, onChange, disabled, className, multiline }) {
  if (disabled) {
    return <span className={cn("text-sm", className)}>{value || "—"}</span>;
  }
  if (multiline) {
    return (
      <textarea
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value)}
        rows={2}
        className={cn("w-full min-w-[140px] border border-border bg-card px-2 py-1 text-sm", className)}
      />
    );
  }
  return (
    <input
      type="text"
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value)}
      className={cn("w-full min-w-[80px] border border-border bg-card px-2 py-1 text-sm", className)}
    />
  );
}

function SelectCell({ value, onChange, options, disabled, className }) {
  if (disabled) {
    const label = options.find((o) => o.id === value)?.label || value || "—";
    return <span className={cn("text-sm", className)}>{label}</span>;
  }
  return (
    <select
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value)}
      className={cn("w-full min-w-[120px] border border-border bg-card px-2 py-1 text-sm", className)}
    >
      {options.map((o) => (
        <option key={o.id || "__blank"} value={o.id}>{o.label}</option>
      ))}
    </select>
  );
}

function BuQuarterAllocation({ allocation, entities, onChange, readOnly }) {
  const bus = (entities || []).map((e) => e.unit_spv_name).filter(Boolean);
  const alloc = allocation || { q1: [], q2: [], q3: [], q4: [] };
  const quarters = [
    { key: "q1", label: "Q1" },
    { key: "q2", label: "Q2" },
    { key: "q3", label: "Q3" },
    { key: "q4", label: "Q4" },
  ];

  const toggle = (qKey, bu) => {
    if (readOnly) return;
    const current = new Set(alloc[qKey] || []);
    if (current.has(bu)) current.delete(bu);
    else current.add(bu);
    onChange({ ...alloc, [qKey]: Array.from(current) });
  };

  if (!bus.length) {
    return <div className="text-xs text-muted-foreground">Add business units in List of Entities to allocate quarters.</div>;
  }

  return (
    <div className="overflow-x-auto border border-border">
      <table className="tbl w-full text-xs">
        <thead>
          <tr>
            <th className="text-left">Business unit</th>
            {quarters.map((q) => <th key={q.key}>{q.label}</th>)}
          </tr>
        </thead>
        <tbody>
          {bus.map((bu) => (
            <tr key={bu}>
              <td className="text-left max-w-[220px] truncate" title={bu}>{bu}</td>
              {quarters.map((q) => {
                const checked = (alloc[q.key] || []).includes(bu);
                return (
                  <td key={q.key} className="text-center">
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={readOnly}
                      onChange={() => toggle(q.key, bu)}
                      aria-label={`${bu} ${q.label}`}
                    />
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AuditScopeEditor({ rows, onChange, readOnly, schema, entities, packId, sessionId }) {
  const categories = schema?.scope_categories || [];
  const options = schema?.scope_options || [];
  const functionalAreas = schema?.functional_areas || [];
  const teamLeads = schema?.audit_team_leads || [];
  const teamMembers = schema?.audit_team_members || [];
  const teamLeadOptions = useMemo(
    () => [
      { id: "", label: "— Unassigned —" },
      ...teamLeads.map((u) => ({
        id: u.id,
        label: `${u.name}${u.role ? ` · ${u.role}` : ""}`,
        name: u.name,
      })),
    ],
    [teamLeads],
  );
  const [expanded, setExpanded] = useState(null);
  const [drOpen, setDrOpen] = useState(false);
  const [drRowIdx, setDrRowIdx] = useState(null);

  const blankRow = () => ({
    sr_no: "",
    scope: "",
    category: "core",
    functional_area: "cross_cutting",
    q1: "",
    q2: "",
    q3: "",
    q4: "",
    remarks: "",
    team_lead_id: "",
    team_lead_name: "",
    reminder_emails: [],
    bu_allocation: { q1: [], q2: [], q3: [], q4: [] },
  });

  const setRow = (idx, patch) => {
    const next = rows.map((r, i) => (i === idx ? { ...r, ...patch } : r));
    onChange(next);
  };
  const removeRow = (idx) => onChange(rows.filter((_, i) => i !== idx));
  const addRow = () => onChange([...(rows || []), blankRow()]);

  const assignTeamLead = (idx, userId) => {
    const user = teamLeads.find((u) => u.id === userId);
    setRow(idx, {
      team_lead_id: userId || "",
      team_lead_name: user?.name || "",
    });
  };

  const openDataRequirement = (idx) => {
    setDrRowIdx(idx);
    setDrOpen(true);
  };

  const drRow = drRowIdx != null ? (rows || [])[drRowIdx] : null;
  const colCount = readOnly ? 12 : 13;

  return (
    <div className="space-y-3" data-testid="ia-scope-audit-scope-editor">
      <div className="overflow-x-auto border border-border">
        <table className="tbl w-full text-sm">
          <thead>
            <tr>
              <th className="w-14 text-left">Sr</th>
              <th className="text-left">Scope</th>
              <th className="text-left">Category</th>
              <th className="text-left">Functional area</th>
              <th>Q1</th>
              <th>Q2</th>
              <th>Q3</th>
              <th>Q4</th>
              <th className="text-left">Remarks</th>
              <th className="w-40 text-left">Team Lead</th>
              <th className="w-24">BU alloc</th>
              <th className="w-28">Data req</th>
              {!readOnly && <th className="w-14"> </th>}
            </tr>
          </thead>
          <tbody>
            {(rows || []).map((row, idx) => (
              <React.Fragment key={idx}>
                <tr>
                  <td>
                    <EditableCell value={row.sr_no} disabled={readOnly} onChange={(v) => setRow(idx, { sr_no: v })} />
                  </td>
                  <td>
                    <EditableCell value={row.scope} disabled={readOnly} multiline onChange={(v) => setRow(idx, { scope: v })} />
                  </td>
                  <td>
                    <SelectCell
                      value={row.category || "core"}
                      disabled={readOnly}
                      options={categories}
                      onChange={(v) => setRow(idx, { category: v })}
                    />
                  </td>
                  <td>
                    <SelectCell
                      value={row.functional_area || "cross_cutting"}
                      disabled={readOnly}
                      options={functionalAreas}
                      onChange={(v) => setRow(idx, { functional_area: v })}
                    />
                  </td>
                  {["q1", "q2", "q3", "q4"].map((q) => (
                    <td key={q}>
                      <SelectCell
                        value={row[q] ?? ""}
                        disabled={readOnly}
                        options={options}
                        onChange={(v) => setRow(idx, { [q]: v })}
                        className="min-w-[72px]"
                      />
                    </td>
                  ))}
                  <td>
                    <EditableCell value={row.remarks} disabled={readOnly} multiline onChange={(v) => setRow(idx, { remarks: v })} />
                  </td>
                  <td>
                    {readOnly ? (
                      <div className="text-xs min-w-[120px]">
                        <div className="font-medium">{row.team_lead_name || "—"}</div>
                        <div className="text-[10px] text-muted-foreground mono">
                          {row.team_lead_name ? "Team Lead" : "Unassigned"}
                        </div>
                      </div>
                    ) : (
                      <div className="min-w-[140px]">
                        <select
                          value={row.team_lead_id || ""}
                          onChange={(e) => assignTeamLead(idx, e.target.value)}
                          className="w-full border border-border bg-card px-2 py-1 text-xs"
                        >
                          {teamLeadOptions.map((o) => (
                            <option key={o.id || "blank"} value={o.id}>{o.label}</option>
                          ))}
                        </select>
                        {row.team_lead_name && (
                          <div className="text-[10px] text-muted-foreground mt-0.5 truncate" title={row.team_lead_name}>
                            {row.team_lead_name}
                          </div>
                        )}
                      </div>
                    )}
                  </td>
                  <td className="text-center">
                    <button
                      type="button"
                      onClick={() => setExpanded(expanded === idx ? null : idx)}
                      className="text-[10px] mono uppercase text-primary hover:underline"
                    >
                      {expanded === idx ? "Hide" : "Edit"}
                    </button>
                    <div className="text-[10px] text-muted-foreground mono mt-0.5">
                      {(["q1", "q2", "q3", "q4"].reduce((n, q) => n + ((row.bu_allocation || {})[q] || []).length, 0))} BUs
                    </div>
                  </td>
                  <td className="text-center">
                    <button
                      type="button"
                      onClick={() => openDataRequirement(idx)}
                      disabled={!packId && !sessionId}
                      className="inline-flex items-center gap-1 text-[10px] mono uppercase text-primary hover:underline disabled:opacity-40 disabled:no-underline"
                      title={!packId && !sessionId ? "Open a pack or upload session first" : "Open data requirements"}
                    >
                      <ListChecks className="w-3 h-3" />
                      Data req
                    </button>
                    {row.team_lead_name && (
                      <div className="text-[10px] text-muted-foreground mt-0.5 truncate max-w-[110px] mx-auto" title={row.team_lead_name}>
                        TL: {row.team_lead_name}
                      </div>
                    )}
                  </td>
                  {!readOnly && (
                    <td>
                      <button type="button" onClick={() => removeRow(idx)} className="text-[10px] mono uppercase text-crit hover:underline">
                        Del
                      </button>
                    </td>
                  )}
                </tr>
                {expanded === idx && (
                  <tr>
                    <td colSpan={colCount} className="bg-secondary/20 px-4 py-3">
                      <div className="mono text-[10px] uppercase text-muted-foreground mb-2">
                        Quarter-wise business unit allocation — {row.scope || `row ${idx + 1}`}
                        {row.team_lead_name ? ` · Lead ${row.team_lead_name}` : ""}
                      </div>
                      <BuQuarterAllocation
                        allocation={row.bu_allocation}
                        entities={entities}
                        readOnly={readOnly}
                        onChange={(bu_allocation) => setRow(idx, { bu_allocation })}
                      />
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
            {!rows?.length && (
              <tr>
                <td colSpan={colCount} className="text-muted-foreground text-sm px-3 py-4">No audit scope rows</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {!readOnly && (
        <button type="button" onClick={addRow} className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60">
          Add scope row
        </button>
      )}

      <DataRequirementModal
        open={drOpen}
        onOpenChange={setDrOpen}
        packId={packId}
        sessionId={sessionId}
        scopeRowIndex={drRowIdx}
        scopeSrNo={drRow?.sr_no != null ? String(drRow.sr_no) : ""}
        scopeLabel={drRow?.scope || ""}
        teamLeadName={drRow?.team_lead_name || ""}
        teamMembers={teamMembers}
        readOnly={readOnly}
        scopeReminderEmails={drRow?.reminder_emails || []}
        onScopeReminderEmailsChange={(emails) => {
          if (drRowIdx == null) return;
          setRow(drRowIdx, { reminder_emails: emails });
        }}
      />
    </div>
  );
}

function SheetEditor({ pack, onChange, readOnly, schema, packId, sessionId }) {
  const [tab, setTab] = useState("entities");
  const active = SHEET_TABS.find((t) => t.id === tab) || SHEET_TABS[0];

  const updateEntities = (rows) => onChange({ ...pack, entities: rows });
  const updateTbd = (rows) => onChange({ ...pack, tbd_notes: rows });
  const updateScope = (rows) => onChange({ ...pack, audit_scope: rows });
  const updateArea = (areaId, area) => onChange({
    ...pack,
    process_areas: { ...(pack.process_areas || {}), [areaId]: area },
  });

  const area = active.kind === "process"
    ? (pack.process_areas || {})[active.area] || { id: active.area, title: active.label, rows: [], with_quarters: PROCESS_WITH_Q.has(active.area) }
    : null;

  return (
    <div className="space-y-4" data-testid="ia-scope-sheet-editor">
      <div className="flex flex-wrap gap-1 border-b border-border pb-2">
        {SHEET_TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={cn(
              "px-3 py-1.5 text-[11px] mono uppercase tracking-wider border",
              tab === t.id ? "border-primary bg-primary text-primary-foreground" : "border-border hover:bg-secondary/60",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {active.kind === "entities" && (
        <EditableTable
          readOnly={readOnly}
          columns={[
            { key: "sr_no", label: "Sr. No", width: "80px" },
            { key: "unit_spv_name", label: "Unit/SPV name" },
            { key: "auditor_name", label: "Auditor Name" },
          ]}
          rows={pack.entities || []}
          onChange={updateEntities}
          blankRow={() => ({ sr_no: "", unit_spv_name: "", auditor_name: "" })}
        />
      )}

      {active.kind === "tbd" && (
        <EditableTable
          readOnly={readOnly}
          columns={[
            { key: "text", label: "Note", multiline: true },
            { key: "note", label: "Follow-up", multiline: true },
          ]}
          rows={pack.tbd_notes || []}
          onChange={updateTbd}
          blankRow={() => ({ text: "", note: "" })}
        />
      )}

      {active.kind === "audit_scope" && (
        <AuditScopeEditor
          rows={pack.audit_scope || []}
          onChange={updateScope}
          readOnly={readOnly}
          schema={schema}
          entities={pack.entities || []}
          packId={packId}
          sessionId={sessionId}
        />
      )}

      {active.kind === "process" && area && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <span className="text-xs mono uppercase text-muted-foreground">Sheet title</span>
            <EditableCell
              value={area.title}
              disabled={readOnly}
              onChange={(v) => updateArea(active.area, { ...area, title: v })}
              className="max-w-xl font-medium"
            />
          </div>
          <EditableTable
            readOnly={readOnly}
            columns={[
              { key: "process_sr", label: "Sr.No", width: "70px" },
              { key: "sub_process", label: "Sub Process" },
              { key: "checkpoint_sr", label: "Sr.No", width: "70px" },
              { key: "checkpoint", label: "Checkpoint", multiline: true },
              ...((area.with_quarters ?? PROCESS_WITH_Q.has(active.area))
                ? [
                  { key: "q1", label: "Q1", width: "56px" },
                  { key: "q2", label: "Q2", width: "56px" },
                  { key: "q3", label: "Q3", width: "56px" },
                  { key: "q4", label: "Q4", width: "56px" },
                ]
                : []),
            ]}
            rows={area.rows || []}
            onChange={(rows) => updateArea(active.area, { ...area, rows })}
            blankRow={() => ({
              process_sr: "",
              sub_process: "",
              checkpoint_sr: "",
              checkpoint: "",
              q1: "",
              q2: "",
              q3: "",
              q4: "",
            })}
          />
        </div>
      )}
    </div>
  );
}

function EditableTable({ columns, rows, onChange, blankRow, readOnly }) {
  const setCell = (idx, key, value) => {
    const next = rows.map((r, i) => (i === idx ? { ...r, [key]: value } : r));
    onChange(next);
  };
  const removeRow = (idx) => onChange(rows.filter((_, i) => i !== idx));
  const addRow = () => onChange([...(rows || []), blankRow()]);

  return (
    <div className="space-y-2">
      <div className="overflow-x-auto border border-border">
        <table className="tbl w-full text-sm">
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.key} style={c.width ? { width: c.width } : undefined} className="text-left">
                  {c.label}
                </th>
              ))}
              {!readOnly && <th className="w-16"> </th>}
            </tr>
          </thead>
          <tbody>
            {(rows || []).map((row, idx) => (
              <tr key={idx}>
                {columns.map((c) => (
                  <td key={c.key} className="align-top">
                    <EditableCell
                      value={row[c.key]}
                      disabled={readOnly}
                      multiline={c.multiline}
                      onChange={(v) => setCell(idx, c.key, v)}
                    />
                  </td>
                ))}
                {!readOnly && (
                  <td>
                    <button
                      type="button"
                      onClick={() => removeRow(idx)}
                      className="text-[10px] mono uppercase text-crit hover:underline"
                    >
                      Del
                    </button>
                  </td>
                )}
              </tr>
            ))}
            {!rows?.length && (
              <tr>
                <td colSpan={columns.length + (readOnly ? 0 : 1)} className="text-muted-foreground text-sm px-3 py-4">
                  No rows
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {!readOnly && (
        <button
          type="button"
          onClick={addRow}
          className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
        >
          Add row
        </button>
      )}
    </div>
  );
}

export default function IaScopeIngestion() {
  const [section, setSection] = useState("dashboard"); // dashboard | pack
  const [mode, setMode] = useState("wizard"); // wizard | live
  const [step, setStep] = useState(1);
  const [schema, setSchema] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [uploadMeta, setUploadMeta] = useState(null);
  const [mapping, setMapping] = useState(null);
  const [preview, setPreview] = useState(null);
  const [pack, setPack] = useState(null);
  const [fy, setFy] = useState("2026-27");
  const [period, setPeriod] = useState("Q1");
  const [commitResult, setCommitResult] = useState(null);
  const [live, setLive] = useState(null);
  const [versions, setVersions] = useState([]);
  const [viewPack, setViewPack] = useState(null);
  const [liveEditing, setLiveEditing] = useState(false);
  const [loading, setLoading] = useState(false);
  const [dashFocusPackId, setDashFocusPackId] = useState("");

  useEffect(() => {
    api.get("/ia-scope/schema")
      .then((r) => setSchema(r.data))
      .catch((e) => toast.error(apiErrorMessage(e, "Failed to load IA Scope schema")));
    refreshLive();
  }, []);

  const refreshLive = async () => {
    try {
      const [liveRes, verRes] = await Promise.all([
        api.get("/ia-scope/live"),
        api.get("/ia-scope/versions"),
      ]);
      setLive(liveRes.data.live || null);
      setVersions(verRes.data.versions || []);
    } catch {
      /* optional on first load */
    }
  };

  const initSession = useCallback(async () => {
    if (sessionId) return sessionId;
    const r = await api.post("/ia-scope/session");
    setSessionId(r.data.session_id);
    return r.data.session_id;
  }, [sessionId]);

  const handleUpload = async (file) => {
    setLoading(true);
    try {
      const sid = await initSession();
      const form = new FormData();
      form.append("file", file);
      const r = await api.post(`/ia-scope/upload/${sid}`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setUploadMeta(r.data);
      setFy(r.data.fy || "2026-27");
      setPeriod(r.data.period || "Q1");
      toast.success(`${file.name} uploaded · ${r.data.mapped_sheets} sheets mapped`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setLoading(false);
    }
  };

  const loadMapping = async () => {
    if (!sessionId) return toast.error("Upload a workbook first");
    setLoading(true);
    try {
      const r = await api.get(`/ia-scope/mapping/${sessionId}`);
      setMapping(r.data);
      setStep(2);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load mapping"));
    } finally {
      setLoading(false);
    }
  };

  const loadPreview = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const r = await api.get(`/ia-scope/preview/${sessionId}`);
      setPreview(r.data);
      setPack(r.data.pack);
      setFy(r.data.fy || fy);
      setPeriod(r.data.period || period);
      setStep(3);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load preview"));
    } finally {
      setLoading(false);
    }
  };

  const savePreviewEdits = async () => {
    if (!sessionId || !pack) return;
    setLoading(true);
    try {
      const r = await api.patch(`/ia-scope/preview/${sessionId}`, { fy, period, pack });
      setPreview(r.data);
      setPack(r.data.pack);
      toast.success("Preview saved in session");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to save preview"));
    } finally {
      setLoading(false);
    }
  };

  const runCommit = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      await api.patch(`/ia-scope/preview/${sessionId}`, { fy, period, pack });
      const r = await api.post(`/ia-scope/commit/${sessionId}`);
      setCommitResult(r.data);
      setStep(4);
      toast.success(r.data.message);
      await refreshLive();
      setDashFocusPackId(r.data.pack_id || "");
      setSection("dashboard");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Commit failed"));
    } finally {
      setLoading(false);
    }
  };

  const openLiveEditor = async () => {
    setLoading(true);
    try {
      await refreshLive();
      const r = await api.get("/ia-scope/live");
      if (!r.data.live) {
        toast.error("No live IA Scope pack yet — commit one first");
        return;
      }
      setLive(r.data.live);
      setPack(r.data.live.sheets);
      setFy(r.data.live.fy);
      setPeriod(r.data.live.period);
      setViewPack(r.data.live);
      setLiveEditing(false);
      setMode("live");
      setSection("pack");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load live pack"));
    } finally {
      setLoading(false);
    }
  };

  const saveLive = async () => {
    if (!pack) return;
    setLoading(true);
    try {
      const r = await api.patch("/ia-scope/live", { fy, period, sheets: pack });
      setLive(r.data.live);
      setViewPack(r.data.live);
      setPack(r.data.live.sheets);
      toast.success("Live IA Scope pack saved");
      await refreshLive();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setLoading(false);
    }
  };

  const openVersion = async (id) => {
    setLoading(true);
    try {
      const r = await api.get(`/ia-scope/packs/${id}`);
      setViewPack(r.data);
      setPack(r.data.sheets);
      setFy(r.data.fy);
      setPeriod(r.data.period);
      setLiveEditing(false);
      setMode("live");
      setSection("pack");
      setDashFocusPackId(id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to open version"));
    } finally {
      setLoading(false);
    }
  };

  const openPackFromDashboard = async (id) => {
    if (!id) {
      setSection("pack");
      setMode("wizard");
      return;
    }
    await openVersion(id);
  };

  const openScopeFromDashboard = async (packId, scopeRowIndex) => {
    await openVersion(packId);
    // Soft hint — user lands on Audit Scope tab via SheetEditor default entities;
    // they can click Audit Scope. Optionally we could pass initial tab later.
    toast.message(`Opened pack — review Audit Scope row ${Number(scopeRowIndex) + 1}`);
  };

  const resetWizard = () => {
    setSection("pack");
    setMode("wizard");
    setStep(1);
    setSessionId(null);
    setUploadMeta(null);
    setMapping(null);
    setPreview(null);
    setPack(null);
    setCommitResult(null);
    setViewPack(null);
    setLiveEditing(false);
  };

  const mappingReady = mapping?.mapping?.ready;
  const previewReady = preview?.ready_to_commit;
  const selectedPack = viewPack || live;
  const selectedIsLive = selectedPack?.status === "live";
  const editingReadOnly = !liveEditing || !selectedIsLive;

  const summaryCounts = useMemo(() => {
    if (!pack) return null;
    return {
      entities: pack.entities?.length || 0,
      tbd: pack.tbd_notes?.length || 0,
      scope: pack.audit_scope?.length || 0,
      processRows: Object.values(pack.process_areas || {}).reduce((n, a) => n + (a.rows?.length || 0), 0),
    };
  }, [pack]);

  if (!schema) return <Loading />;

  return (
    <div data-testid="ia-scope-ingestion" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Operational Work"
        title="IA Scope"
        right={
          <div className="flex gap-2">
            <button
              type="button"
              onClick={openLiveEditor}
              className="flex items-center gap-2 px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
            >
              <Pencil className="w-3.5 h-3.5" /> View live pack
            </button>
            <button
              type="button"
              onClick={resetWizard}
              className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
            >
              New upload
            </button>
          </div>
        }
      />

      <div className="flex flex-wrap gap-1 border-b border-border pb-2" data-testid="ia-scope-section-tabs">
        {PAGE_SECTIONS.map((s) => {
          const Icon = s.icon;
          return (
            <button
              key={s.id}
              type="button"
              onClick={() => setSection(s.id)}
              className={cn(
                "flex items-center gap-2 px-4 py-2 text-xs mono uppercase tracking-wider border",
                section === s.id
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border hover:bg-secondary/60 text-muted-foreground",
              )}
            >
              <Icon className="w-3.5 h-3.5" />
              {s.label}
            </button>
          );
        })}
      </div>

      {section === "dashboard" && (
        <IaScopeSubmissionDashboard
          packId={dashFocusPackId || live?.id || selectedPack?.id}
          versions={versions}
          live={live}
          onOpenPack={openPackFromDashboard}
          onOpenScope={openScopeFromDashboard}
        />
      )}

      {section === "pack" && mode === "wizard" && (
        <>
          <StepBar step={step} />

          {step === 1 && (
            <div className="space-y-6">
              <Card className="p-5">
                <p className="text-sm text-muted-foreground mb-4">
                  Upload a Sample-2 style IA Scope workbook (Retail Malls). All sheets are staged,
                  mapped to the IA Scope schema, editable, then committed as a versioned FY/period pack.
                </p>
                <div className={cn(
                  "border-2 border-dashed p-8 flex flex-col gap-3 items-start",
                  uploadMeta ? "border-emerald-300 bg-emerald-50/30" : "border-border",
                )}>
                  <div className="flex items-center gap-3">
                    <FileSpreadsheet className={cn("w-8 h-8", uploadMeta ? "text-good" : "text-muted-foreground")} />
                    <div>
                      <div className="font-medium">IA Scope workbook (.xlsx)</div>
                      <div className="text-xs text-muted-foreground">
                        e.g. Sample 2 - IA Scope Q1 2026-27- Retail (Malls).xlsx
                      </div>
                    </div>
                  </div>
                  {uploadMeta ? (
                    <div className="text-xs mono bg-card border border-border px-3 py-2 space-y-1 w-full max-w-xl">
                      <div>{uploadMeta.filename} · {uploadMeta.mapped_sheets}/{schema.sheets?.length || 10} sheets · {uploadMeta.coverage_pct}% coverage</div>
                      <div>FY {uploadMeta.fy} · {uploadMeta.period} · {(uploadMeta.excel_sheets || []).join(", ")}</div>
                    </div>
                  ) : (
                    <div className="text-xs text-muted-foreground mono">No file uploaded</div>
                  )}
                  <label className="px-4 py-2 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider cursor-pointer">
                    {uploadMeta ? "Replace file" : "Choose file"}
                    <input
                      type="file"
                      accept=".xlsx,.xls"
                      className="hidden"
                      disabled={loading}
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleUpload(f);
                        e.target.value = "";
                      }}
                    />
                  </label>
                </div>
              </Card>
              <div className="flex justify-end">
                <button
                  type="button"
                  disabled={!uploadMeta || loading}
                  onClick={loadMapping}
                  className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider disabled:opacity-40"
                >
                  Review mapping <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {step === 2 && mapping && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <KpiTile label="Mapped sheets" value={`${mapping.mapping?.mapped_sheets || 0}/${mapping.mapping?.total_sheets || 10}`} tone="info" />
                <KpiTile label="Coverage" value={`${mapping.mapping?.coverage_pct || 0}%`} tone={mapping.mapping?.coverage_pct >= 80 ? "good" : "warn"} />
                <KpiTile label="FY" value={mapping.fy || "—"} tone="ink" />
                <KpiTile label="Period" value={mapping.period || "—"} tone="ink" />
              </div>
              <Card>
                <CardHeader eyebrow="Mapping" title="Excel sheets → IA Scope schema" />
                <div className="overflow-x-auto">
                  <table className="tbl w-full text-sm">
                    <thead>
                      <tr>
                        <th className="text-left">Schema sheet</th>
                        <th className="text-left">Excel sheet</th>
                        <th>Rows</th>
                        <th>Field coverage</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(mapping.mapping?.sheets || []).map((s) => (
                        <tr key={s.sheet_id}>
                          <td className="mono text-[11px] text-left">{s.sheet_id}</td>
                          <td className="text-left">{s.excel_sheet || "—"}</td>
                          <td>{fmtNum(s.row_count)}</td>
                          <td>{s.coverage_pct}%</td>
                          <td>
                            {s.status === "mapped" ? (
                              <span className="text-good inline-flex items-center gap-1 justify-center"><CheckCircle2 className="w-3.5 h-3.5" /> Mapped</span>
                            ) : (
                              <span className="text-crit inline-flex items-center gap-1 justify-center"><XCircle className="w-3.5 h-3.5" /> Missing</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {mapping.mapping?.missing_required?.length > 0 && (
                  <div className="p-4 text-sm text-crit border-t border-red-100 bg-red-50/40">
                    Required sheets missing: {mapping.mapping.missing_required.join(", ")}
                  </div>
                )}
              </Card>
              <div className="flex justify-between">
                <button type="button" onClick={() => setStep(1)} className="flex items-center gap-2 px-4 py-2 border border-border text-xs mono uppercase hover:bg-secondary/60">
                  <ArrowLeft className="w-4 h-4" /> Back
                </button>
                <button
                  type="button"
                  disabled={!mappingReady || loading}
                  onClick={loadPreview}
                  className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider disabled:opacity-40"
                >
                  Preview & edit <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {step === 3 && pack && (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                <KpiTile label="Entities" value={fmtNum(summaryCounts?.entities)} tone="info" />
                <KpiTile label="Audit scope" value={fmtNum(summaryCounts?.scope)} tone="info" />
                <KpiTile label="TBD notes" value={fmtNum(summaryCounts?.tbd)} tone="ink" />
                <KpiTile label="Checkpoint rows" value={fmtNum(summaryCounts?.processRows)} tone="ink" />
                <KpiTile label="Ready" value={previewReady ? "Yes" : "No"} tone={previewReady ? "good" : "crit"} />
              </div>
              <Card className="p-5">
                <div className="flex flex-wrap gap-4 mb-4 items-end">
                  <label className="text-xs space-y-1">
                    <span className="mono uppercase text-muted-foreground">FY</span>
                    <input value={fy} onChange={(e) => setFy(e.target.value)} className="block border border-border px-2 py-1.5 text-sm" />
                  </label>
                  <label className="text-xs space-y-1">
                    <span className="mono uppercase text-muted-foreground">Period</span>
                    <input value={period} onChange={(e) => setPeriod(e.target.value)} className="block border border-border px-2 py-1.5 text-sm" />
                  </label>
                  <button type="button" onClick={savePreviewEdits} disabled={loading} className="flex items-center gap-2 px-3 py-2 text-xs mono uppercase border border-border hover:bg-secondary/60">
                    <Save className="w-3.5 h-3.5" /> Save session edits
                  </button>
                </div>
                <p className="text-xs text-muted-foreground mb-4">
                  Database preview — edit any cell below. Commit will create the next version for FY {fy} {period}.
                </p>
                <SheetEditor pack={pack} onChange={setPack} readOnly={false} schema={schema} sessionId={sessionId} />
              </Card>
              <div className="flex justify-between">
                <button type="button" onClick={() => setStep(2)} className="flex items-center gap-2 px-4 py-2 border border-border text-xs mono uppercase hover:bg-secondary/60">
                  <ArrowLeft className="w-4 h-4" /> Back to mapping
                </button>
                <button
                  type="button"
                  disabled={loading || !previewReady}
                  onClick={runCommit}
                  className="flex items-center gap-2 px-5 py-2.5 bg-emerald-700 text-white text-xs mono uppercase tracking-wider disabled:opacity-40"
                >
                  <Rocket className="w-4 h-4" /> Push to database
                </button>
              </div>
            </div>
          )}

          {step === 4 && commitResult && (
            <Card className="p-8 text-center space-y-4">
              <CheckCircle2 className="w-16 h-16 text-good mx-auto" />
              <h3 className="text-xl font-medium">IA Scope pack committed</h3>
              <p className="text-sm text-muted-foreground max-w-lg mx-auto">{commitResult.message}</p>
              <div className="grid grid-cols-3 gap-4 max-w-md mx-auto pt-4">
                <KpiTile label="Pack" value={commitResult.pack_id} tone="good" />
                <KpiTile label="Version" value={`v${commitResult.version}`} tone="info" />
                <KpiTile label="Entities" value={fmtNum(commitResult.summary?.entities)} tone="ink" />
              </div>
              <div className="pt-4 flex justify-center gap-3">
                <button type="button" onClick={openLiveEditor} className="px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider">
                  View live pack
                </button>
                <button type="button" onClick={resetWizard} className="px-5 py-2.5 border border-border text-xs mono uppercase hover:bg-secondary/60">
                  Upload another
                </button>
              </div>
            </Card>
          )}
        </>
      )}

      {section === "pack" && mode === "live" && (
        <div className="space-y-6">
          <div className="flex flex-col lg:flex-row gap-6">
            <div className="lg:w-64 shrink-0 space-y-3">
              <Card className="p-4">
                <div className="flex items-center gap-2 mb-3 text-xs mono uppercase text-muted-foreground">
                  <History className="w-3.5 h-3.5" /> Versions
                </div>
                <div className="space-y-1 max-h-80 overflow-y-auto">
                  {versions.map((v) => (
                    <button
                      key={v.id}
                      type="button"
                      onClick={() => openVersion(v.id)}
                      className={cn(
                        "w-full text-left px-2 py-2 text-xs border border-transparent hover:border-border",
                        selectedPack?.id === v.id && "bg-secondary/60 border-border",
                      )}
                    >
                      <div className="font-medium">{v.fy} {v.period} · v{v.version}</div>
                      <div className="mono text-[10px] text-muted-foreground uppercase">{v.status}</div>
                    </button>
                  ))}
                  {!versions.length && <div className="text-xs text-muted-foreground">No versions yet</div>}
                </div>
              </Card>
              <button type="button" onClick={() => { setMode("wizard"); setStep(1); }} className="w-full px-3 py-2 text-xs mono uppercase border border-border hover:bg-secondary/60">
                Back to upload wizard
              </button>
            </div>
            <div className="flex-1 space-y-4">
              <div className="flex flex-wrap items-end gap-3">
                <label className="text-xs space-y-1">
                  <span className="mono uppercase text-muted-foreground">FY</span>
                  <input value={fy} disabled={editingReadOnly} onChange={(e) => setFy(e.target.value)} className="block border border-border px-2 py-1.5 text-sm disabled:opacity-60" />
                </label>
                <label className="text-xs space-y-1">
                  <span className="mono uppercase text-muted-foreground">Period</span>
                  <input value={period} disabled={editingReadOnly} onChange={(e) => setPeriod(e.target.value)} className="block border border-border px-2 py-1.5 text-sm disabled:opacity-60" />
                </label>
                {selectedPack && !liveEditing && selectedIsLive && (
                  <button
                    type="button"
                    onClick={() => setLiveEditing(true)}
                    data-testid="ia-scope-make-editable"
                    className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground text-xs mono uppercase"
                  >
                    <Pencil className="w-3.5 h-3.5" /> Make editable
                  </button>
                )}
                {liveEditing && selectedIsLive && (
                  <>
                    <button type="button" onClick={saveLive} disabled={loading} className="flex items-center gap-2 px-4 py-2 bg-primary text-primary-foreground text-xs mono uppercase">
                      <Save className="w-3.5 h-3.5" /> Save live pack
                    </button>
                    <button
                      type="button"
                      onClick={() => setLiveEditing(false)}
                      className="px-4 py-2 text-xs mono uppercase border border-border hover:bg-secondary/60"
                    >
                      Back to preview
                    </button>
                  </>
                )}
              </div>
              {selectedPack && !liveEditing && (
                <div className="text-xs bg-secondary/40 border border-border px-3 py-2">
                  {selectedIsLive
                    ? "Preview mode — select a version in the sidebar, then click Make editable to change fields."
                    : "Archived version — preview only. Select the LIVE version to enable editing."}
                </div>
              )}
              {pack ? (
                <Card className="p-5">
                  <SheetEditor
                    pack={pack}
                    onChange={setPack}
                    readOnly={editingReadOnly}
                    schema={schema}
                    packId={selectedPack?.id || selectedPack?._id}
                  />
                </Card>
              ) : (
                <Card className="p-8 text-center text-muted-foreground">No pack loaded</Card>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
