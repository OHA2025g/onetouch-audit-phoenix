import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import ObservationSlidePreview from "@/components/ObservationSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import {
  Plus,
  Minus,
  Save,
  Trash2,
  Eye,
  FilePlus2,
  RefreshCw,
  Send,
  Download,
  Image as ImageIcon,
  FileText,
  CheckCircle2,
  ArrowLeft,
  Link2,
  Lock,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  stripObservationTotalRows,
  withObservationTableTotal,
} from "@/lib/observationTable";

const EMPTY_FORM = {
  title: "",
  area: "",
  risk_category: "People & System",
  risk_rating: "Medium",
  point_type: "New",
  background: "",
  observation: "",
  observation_footnotes: "",
  table_amount_note: "(₹ in lakhs)",
  root_cause: "",
  implication_risk: "",
  recommendation: "",
  management_response: {
    incident_fix: "",
    systemic_fix: "",
    person_responsible: "",
    target_date: "",
    owner_email: "",
    owner_user_id: "",
  },
  observation_table: {
    headers: [
      "Customer name",
      "Unit No.",
      "Agreement Reg. Date (A)",
      "Date of raising demand (B)",
      "Delay in raising demand (B-A)",
      "Amount",
      "GST on other charges",
    ],
    rows: [["", "", "", "", "", "", ""]],
  },
  include_table: false,
  auditor: "N.A. Shah Associates LLP",
  unique_theme: "",
  is_unique_candidate: false,
  unique_pack_item_id: "",
};

/** Convert stored target_date (DD-MM-YY / YYYY-MM-DD) → YYYY-MM-DD for <input type="date"> */
function toDateInputValue(raw) {
  const s = String(raw || "").trim();
  if (!s) return "";
  if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
  const m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/);
  if (!m) return "";
  let y = Number(m[3]);
  if (y < 100) y += 2000;
  const mm = String(m[2]).padStart(2, "0");
  const dd = String(m[1]).padStart(2, "0");
  return `${y}-${mm}-${dd}`;
}

const STEPS = [
  {
    id: 1,
    title: "Auditor draft",
    blurb: "Fill observation details, save draft, send to management",
  },
  {
    id: 2,
    title: "Management response",
    blurb: "Incident fix, systemic fix, person responsible",
  },
  {
    id: 3,
    title: "Auditor final save",
    blurb: "Add to report library and download",
  },
];

function cloneForm(src = EMPTY_FORM) {
  return {
    ...src,
    management_response: { ...(src.management_response || {}) },
    observation_table: {
      headers: [...(src.observation_table?.headers || [])],
      rows: (src.observation_table?.rows || []).map((r) => [...(r || [])]),
    },
  };
}

function normalizeStatus(raw) {
  const s = String(raw || "draft").toLowerCase().replace(/[\s-]+/g, "_");
  if (["saved", "final", "finalized"].includes(s)) return "finalized";
  if (["send_to_management", "sent_to_management", "management"].includes(s)) return "sent_to_management";
  if (["send_to_auditor", "sent_to_auditor", "returned_to_auditor", "awaiting_final"].includes(s)) {
    return "returned_to_auditor";
  }
  return "draft";
}

function stepFromStatus(status) {
  const s = normalizeStatus(status);
  if (s === "sent_to_management") return 2;
  if (s === "returned_to_auditor" || s === "finalized") return 3;
  return 1;
}

function workflowLabel(status) {
  switch (normalizeStatus(status)) {
    case "draft":
      return "Step 1 · Draft";
    case "sent_to_management":
      return "Step 2 · With management";
    case "returned_to_auditor":
      return "Step 3 · Awaiting final save";
    case "finalized":
      return "Finalized";
    default:
      return status || "Draft";
  }
}

function WorkflowBadge({ status }) {
  const s = normalizeStatus(status);
  return (
    <span
      className={cn(
        "text-[10px] mono uppercase px-1.5 py-0.5 border",
        s === "draft" && "border-amber-300 text-amber-900 bg-amber-50",
        s === "sent_to_management" && "border-violet-300 text-violet-900 bg-violet-50",
        s === "returned_to_auditor" && "border-sky-300 text-sky-900 bg-sky-50",
        s === "finalized" && "border-emerald-300 text-emerald-900 bg-emerald-50",
      )}
    >
      {workflowLabel(s)}
    </span>
  );
}

function TableEditor({ table, onChange, disabled }) {
  const headers = table?.headers || [];
  const rows = table?.rows || [];
  const totalPreview = withObservationTableTotal(headers, rows);
  const totalRow = (totalPreview.rows || []).find(
    (r) => String((r || [])[0] || "").toLowerCase() === "total",
  );

  const setHeader = (ci, value) => {
    const next = headers.map((h, i) => (i === ci ? value : h));
    onChange({ ...table, headers: next });
  };

  const setCell = (ri, ci, value) => {
    const nextRows = rows.map((row, i) => {
      if (i !== ri) return row;
      const width = Math.max(headers.length, (row || []).length, ci + 1);
      const filled = Array.from({ length: width }, (_, j) => (row || [])[j] || "");
      filled[ci] = value;
      return filled;
    });
    onChange({ ...table, rows: nextRows });
  };

  const addCol = () => {
    onChange({
      headers: [...headers, `Column ${headers.length + 1}`],
      rows: rows.map((r) => [...(r || []), ""]),
    });
  };

  const removeCol = () => {
    if (headers.length <= 1) return;
    onChange({
      headers: headers.slice(0, -1),
      rows: rows.map((r) => (r || []).slice(0, -1)),
    });
  };

  const addRow = () => {
    onChange({
      ...table,
      rows: [...rows, Array.from({ length: headers.length || 1 }, () => "")],
    });
  };

  const removeRow = (ri) => {
    onChange({ ...table, rows: rows.filter((_, i) => i !== ri) });
  };

  return (
    <div className="border border-border overflow-x-auto">
      <table className="w-full text-sm min-w-[640px] text-center">
        <thead>
          <tr className="bg-secondary/40">
            {headers.map((h, i) => (
              <th key={`h-${i}`} className="p-1 border border-border text-center">
                <input
                  disabled={disabled}
                  value={h}
                  onChange={(e) => setHeader(i, e.target.value)}
                  className="w-full min-w-[6rem] bg-transparent px-1 py-1 text-[10px] mono uppercase font-semibold text-center"
                />
              </th>
            ))}
            <th className="p-1 border border-border w-14 text-[10px] mono text-center">Row</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr key={`r-${ri}`}>
              {headers.map((_, ci) => (
                <td key={`c-${ri}-${ci}`} className="p-1 border border-border align-middle text-center">
                  <input
                    disabled={disabled}
                    value={(row || [])[ci] || ""}
                    onChange={(e) => setCell(ri, ci, e.target.value)}
                    className="w-full min-w-[5rem] bg-background px-1.5 py-1 text-xs text-center"
                  />
                </td>
              ))}
              <td className="p-1 border border-border text-center">
                <button
                  type="button"
                  disabled={disabled || rows.length <= 1}
                  onClick={() => removeRow(ri)}
                  className="text-[10px] mono text-rose-700 disabled:opacity-40"
                >
                  Del
                </button>
              </td>
            </tr>
          ))}
          {totalRow ? (
            <tr className="bg-[#e8eef5] font-semibold">
              {headers.map((_, ci) => (
                <td key={`t-${ci}`} className="p-1 border border-border align-middle text-center">
                  <div className="px-1.5 py-1 text-xs text-center">{(totalRow || [])[ci] || ""}</div>
                </td>
              ))}
              <td className="p-1 border border-border text-center text-[10px] mono text-muted-foreground">
                Auto
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
      <div className="flex flex-wrap gap-2 p-2 border-t border-border bg-secondary/20">
        <SecondaryButton type="button" disabled={disabled} onClick={addRow}>
          <Plus size={12} /> Add row
        </SecondaryButton>
        <SecondaryButton type="button" disabled={disabled} onClick={addCol}>
          <Plus size={12} /> Add column
        </SecondaryButton>
        <SecondaryButton type="button" disabled={disabled || headers.length <= 1} onClick={removeCol}>
          <Minus size={12} /> Remove column
        </SecondaryButton>
        <span className="text-[10px] mono text-muted-foreground self-center ml-auto">
          Total auto-sums Amount &amp; GST
        </span>
      </div>
    </div>
  );
}

function Field({ label, children, required }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      {required ? " *" : ""}
      <div className="mt-1">{children}</div>
    </label>
  );
}

function StepRail({ step }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
      {STEPS.map((s) => {
        const active = step === s.id;
        const done = step > s.id;
        return (
          <div
            key={s.id}
            className={cn(
              "border px-3 py-2",
              active && "border-foreground bg-secondary/40",
              done && "border-emerald-300 bg-emerald-50/60",
              !active && !done && "border-border opacity-70",
            )}
          >
            <div className="text-[10px] mono uppercase text-muted-foreground">Step {s.id}</div>
            <div className="text-sm font-medium">{s.title}</div>
            <div className="text-[11px] text-muted-foreground mt-0.5">{s.blurb}</div>
          </div>
        );
      })}
    </div>
  );
}

export default function NewAuditObservation() {
  const { isEditMode, hubPath, apiParams, savePayload, reportId: editReportId, backToReportPath } = useReportEditContext();
  const [searchParams] = useSearchParams();
  const deepObservationId = (searchParams.get("observationId") || "").trim();
  const [form, setForm] = useState(() => cloneForm());
  const [saving, setSaving] = useState(false);
  const [savingMode, setSavingMode] = useState("");
  const [items, setItems] = useState([]);
  const [reportId, setReportId] = useState("");
  const [loadingList, setLoadingList] = useState(true);
  const [selectedId, setSelectedId] = useState("");
  const [workflowStatus, setWorkflowStatus] = useState("draft");
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [users, setUsers] = useState([]);
  const [actionTaskId, setActionTaskId] = useState("");
  const [actionPlanStatus, setActionPlanStatus] = useState("open");
  const [closingPlan, setClosingPlan] = useState(false);
  const [uniqueThemes, setUniqueThemes] = useState([]);
  const [promoting, setPromoting] = useState(false);

  const step = stepFromStatus(workflowStatus);
  const isFinalized = normalizeStatus(workflowStatus) === "finalized";
  const canEditStep1 = step === 1 && !isFinalized;
  const canEditStep2 = step === 2 && !isFinalized;
  const canEditStep3 = step === 3 && !isFinalized;
  // Final Save only on step 3
  const finalSaveEnabled = step === 3 && !isFinalized;

  useEffect(() => {
    api.get("/auth/users")
      .then((r) => setUsers(r.data?.users || []))
      .catch(() => setUsers([]));
    api.get("/unique-observations/themes")
      .then((r) => setUniqueThemes(r.data?.themes || []))
      .catch(() => setUniqueThemes([]));
  }, []);

  const setField = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  const setMr = (key, value) =>
    setForm((f) => ({
      ...f,
      management_response: { ...(f.management_response || {}), [key]: value },
    }));

  const onOwnerUserPick = (email) => {
    const u = users.find((x) => (x.email || "").toLowerCase() === String(email || "").toLowerCase());
    setForm((f) => ({
      ...f,
      management_response: {
        ...(f.management_response || {}),
        owner_email: email || "",
        owner_user_id: u?.id || u?.email || "",
        person_responsible: (f.management_response?.person_responsible || u?.name || "").trim()
          || (u?.name || f.management_response?.person_responsible || ""),
      },
    }));
  };

  const preview = useMemo(() => {
    const rawTable = form.include_table
      ? {
          headers: form.observation_table?.headers || [],
          rows: (form.observation_table?.rows || []).filter((r) =>
            (r || []).some((c) => String(c || "").trim()),
          ),
        }
      : null;
    const tables = rawTable
      ? [withObservationTableTotal(rawTable.headers, rawTable.rows)]
      : [];
    return {
      ...form,
      tables,
      implication_risk: form.implication_risk,
      management_response: form.management_response,
    };
  }, [form]);

  const payloadFromForm = useCallback(
    (status) => {
      const tablePayload = form.include_table
        ? withObservationTableTotal(
            form.observation_table?.headers || [],
            form.observation_table?.rows || [],
          )
        : null;
      return {
        title: form.title,
        area: form.area,
        risk_category: form.risk_category,
        risk_rating: form.risk_rating,
        point_type: form.point_type,
        background: form.background,
        observation: form.observation,
        observation_footnotes: form.observation_footnotes,
        table_amount_note: form.table_amount_note,
        root_cause: form.root_cause,
        implication_risk: form.implication_risk,
        recommendation: form.recommendation,
        management_response: form.management_response,
        include_table: form.include_table,
        observation_table: tablePayload,
        auditor: form.auditor,
        workflow_status: status,
        unique_theme: form.unique_theme || "",
        is_unique_candidate: Boolean(form.is_unique_candidate),
        unique_pack_item_id: form.unique_pack_item_id || null,
      };
    },
    [form],
  );

  const loadList = useCallback(async () => {
    setLoadingList(true);
    try {
      const [{ data: manual }, { data: reports }] = await Promise.all([
        api.get("/audit-observations/manual", { params: apiParams }),
        api.get("/audit-observations", { params: { limit: 100 } }),
      ]);
      setItems(manual.observations || []);
      setReportId(manual.report_id || editReportId || "");
      const opts = (reports.items || []).filter(
        (r) => r.seed_key !== "seed:manual_observations_workspace",
      );
      setReportOptions(opts);
      if (isEditMode && editReportId) {
        setTargetReportId(editReportId);
      } else {
        setTargetReportId((prev) => prev || opts[0]?.id || "");
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not load saved observations"));
    } finally {
      setLoadingList(false);
    }
  }, [apiParams, editReportId, isEditMode]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!deepObservationId || !items.length || selectedId === deepObservationId) return;
    const match = items.find((o) => o.id === deepObservationId);
    if (match) loadIntoForm(match);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [deepObservationId, items]);

  const resetForm = () => {
    setForm(cloneForm());
    setSelectedId("");
    setWorkflowStatus("draft");
    setActionTaskId("");
    setActionPlanStatus("open");
  };

  const loadIntoForm = (obs) => {
    setSelectedId(obs.id);
    const status = normalizeStatus(obs.workflow_status);
    setWorkflowStatus(status);
    setActionTaskId(obs.action_task_id || "");
    setActionPlanStatus(obs.action_plan_status || "open");
    setForm(
      cloneForm({
        title: obs.title || "",
        area: obs.area || "",
        risk_category: obs.risk_category || "",
        risk_rating: obs.risk_rating || "Medium",
        point_type: obs.point_type || "New",
        background: obs.background || "",
        observation: obs.observation || "",
        observation_footnotes: obs.observation_footnotes || "",
        table_amount_note: obs.table_amount_note || "(₹ in lakhs)",
        root_cause: obs.root_cause || "",
        implication_risk: obs.implication_risk || obs.implication || "",
        recommendation: obs.recommendation || "",
        management_response: {
          incident_fix: obs.management_response?.incident_fix || "",
          systemic_fix: obs.management_response?.systemic_fix || "",
          person_responsible: obs.management_response?.person_responsible || "",
          target_date: obs.management_response?.target_date || "",
          owner_email: obs.management_response?.owner_email || "",
          owner_user_id: obs.management_response?.owner_user_id || "",
        },
        include_table: Boolean((obs.tables || [])[0]),
        observation_table: (() => {
          const src = (obs.tables || [])[0] || EMPTY_FORM.observation_table;
          return {
            headers: [...(src.headers || [])],
            rows: stripObservationTotalRows(src.rows || []).map((r) => [...(r || [])]),
          };
        })(),
        auditor: obs.auditor || "N.A. Shah Associates LLP",
        unique_theme: obs.unique_theme || "",
        is_unique_candidate: Boolean(obs.is_unique_candidate),
        unique_pack_item_id: obs.unique_pack_item_id || "",
      }),
    );
    if (obs.target_report_id) setTargetReportId(obs.target_report_id);
  };

  const persist = async (nextStatus, { createIfNew = true } = {}) => {
    setSaving(true);
    setSavingMode(nextStatus);
    try {
      const body = payloadFromForm(nextStatus);
      let data;
      if (selectedId && reportId) {
        ({ data } = await api.patch(
          `/audit-observations/${reportId}/observations/${selectedId}`,
          body,
        ));
        const updated = (data.observations || []).find((o) => o.id === selectedId) || data.observation;
        if (updated) loadIntoForm(updated);
        else setWorkflowStatus(normalizeStatus(nextStatus));
      } else if (createIfNew) {
        ({ data } = await api.post("/audit-observations/manual", savePayload(body)));
        const created = data.observation || (data.observations || []).slice(-1)[0];
        setReportId(data.report_id || reportId || editReportId);
        if (created) loadIntoForm(created);
        else setWorkflowStatus(normalizeStatus(nextStatus));
      } else {
        throw new Error("Save the observation first");
      }
      await loadList();
      return true;
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not save observation"));
      return false;
    } finally {
      setSaving(false);
      setSavingMode("");
    }
  };

  const saveDraftStep1 = async () => {
    const ok = await persist("draft");
    if (ok) toast.success("Draft saved (Step 1)");
  };

  const sendToManagement = async () => {
    if (!form.title?.trim() || !form.background?.trim() || !form.observation?.trim()) {
      toast.error("Title, Background and Observation are required before sending");
      return;
    }
    if (!form.management_response?.owner_email?.trim()) {
      toast.error("Owner email is required before sending to management");
      return;
    }
    const ok = await persist("sent_to_management");
    if (ok) toast.success("Sent to management (Step 2)");
  };

  const saveDraftStep2 = async () => {
    const ok = await persist("sent_to_management");
    if (ok) toast.success("Management draft saved");
  };

  const sendBackToAuditor = async () => {
    if (
      !form.management_response?.incident_fix?.trim() &&
      !form.management_response?.systemic_fix?.trim()
    ) {
      toast.error("Provide Incident Fix or Systemic Fix before sending back");
      return;
    }
    if (!form.management_response?.owner_email?.trim()) {
      toast.error("Owner email is required before returning to auditor");
      return;
    }
    if (!form.management_response?.target_date?.trim()) {
      toast.error("Target date is required for the action plan");
      return;
    }
    const ok = await persist("returned_to_auditor");
    if (ok) {
      toast.success("Returned to auditor (Step 3) — action-plan task will be created when owner + plan are set");
    }
  };

  const closeActionPlan = async () => {
    if (!selectedId || !reportId) return;
    setClosingPlan(true);
    try {
      const { data } = await api.patch(
        `/audit-observations/${reportId}/observations/${selectedId}`,
        { action_plan_status: "closed" },
      );
      const updated = (data.observations || []).find((o) => o.id === selectedId);
      if (updated) loadIntoForm(updated);
      else setActionPlanStatus("closed");
      toast.success("Action plan closed");
      await loadList();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not close action plan"));
    } finally {
      setClosingPlan(false);
    }
  };

  const promoteToUniqueRegistry = async () => {
    const rid = reportId || editReportId;
    if (!rid || !selectedId) {
      toast.error("Save the observation first");
      return;
    }
    if (!form.unique_theme?.trim()) {
      toast.error("Enter or select a Unique theme before promoting");
      return;
    }
    setPromoting(true);
    try {
      // Persist tag on observation first
      await persist(workflowStatus || "draft", { createIfNew: false });
      const { data } = await api.post("/unique-observations/promote-from-aor", {
        report_id: rid,
        observation_ids: [selectedId],
        unique_theme: form.unique_theme.trim(),
      });
      const itemId = (data.item_ids || [])[0] || "";
      setForm((f) => ({
        ...f,
        is_unique_candidate: true,
        unique_pack_item_id: itemId || f.unique_pack_item_id,
      }));
      toast.success(`Promoted to Unique registry (${data.added || 1} item)`);
      const { data: themes } = await api.get("/unique-observations/themes");
      setUniqueThemes(themes.themes || []);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not promote to Unique registry"));
    } finally {
      setPromoting(false);
    }
  };

  const finalSave = async () => {
    if (!finalSaveEnabled) return;
    if (!selectedId || !reportId) {
      toast.error("Select or create an observation first");
      return;
    }
    const finalizeTarget = isEditMode ? (editReportId || reportId) : targetReportId;
    if (!finalizeTarget) {
      toast.error("Choose the report library to add this observation to");
      return;
    }
    setSaving(true);
    setSavingMode("finalized");
    try {
      // Persist latest edits first at returned_to_auditor
      await api.patch(`/audit-observations/${reportId}/observations/${selectedId}`, {
        ...payloadFromForm("returned_to_auditor"),
      });
      const { data } = await api.post(
        `/audit-observations/${reportId}/observations/${selectedId}/finalize`,
        { target_report_id: finalizeTarget, report_id: isEditMode ? editReportId : undefined },
      );
      if (data.observation) loadIntoForm(data.observation);
      else setWorkflowStatus("finalized");
      await loadList();
      toast.success(
        isEditMode
          ? "Observation finalized on this report"
          : "Observation finalized and added to report library",
      );
    } catch (e) {
      toast.error(apiErrorMessage(e, "Final save failed"));
    } finally {
      setSaving(false);
      setSavingMode("");
    }
  };

  const downloadExport = async (fmt) => {
    if (!selectedId || !reportId) {
      toast.error("Select a saved observation to download");
      return;
    }
    try {
      const res = await api.get(
        `/audit-observations/${reportId}/observations/${selectedId}/export/${fmt}`,
        { responseType: "blob" },
      );
      const blob = new Blob([res.data]);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const ext = fmt === "docx" || fmt === "doc" || fmt === "word" ? "doc" : fmt;
      a.href = url;
      a.download = `${(form.title || "observation").replace(/[^\w.-]+/g, "_").slice(0, 60)}.${ext}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(apiErrorMessage(e, `Download ${fmt} failed`));
    }
  };

  const remove = async (obs) => {
    if (!reportId || !obs?.id) return;
    if (!window.confirm(`Delete “${obs.title || "observation"}”?`)) return;
    try {
      await api.delete(`/audit-observations/${reportId}/observations/${obs.id}`);
      if (selectedId === obs.id) resetForm();
      await loadList();
      toast.success("Observation removed");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Delete failed"));
    }
  };

  const inputCls =
    "w-full border border-border bg-background px-2.5 py-2 text-sm disabled:opacity-60 disabled:bg-secondary/30";
  const areaCls = `${inputCls} resize-y min-h-[4.5rem]`;

  return (
    <div className="space-y-4">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="New Observation"
        subtitle={
          isEditMode
            ? "3-step workflow on this uploaded report — final save writes in place"
            : "3-step workflow: Auditor → Management → Auditor final save into report library"
        }
        right={
          <div className="flex flex-wrap gap-2">
            {isEditMode ? (
              <SecondaryButton as={Link} to={backToReportPath}>
                <ArrowLeft size={14} /> Back to report
              </SecondaryButton>
            ) : null}
            <SecondaryButton as={Link} to={hubPath}>
              <ArrowLeft size={14} /> {isEditMode ? "Sections hub" : "New Audit Report"}
            </SecondaryButton>
            <SecondaryButton type="button" onClick={loadList} disabled={loadingList}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
            <SecondaryButton type="button" onClick={resetForm}>
              <FilePlus2 size={14} /> New
            </SecondaryButton>
          </div>
        }
      />

      <NewAuditReportSectionNav />

      <StepRail step={step} />

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="text-muted-foreground mono uppercase text-[10px]">Status</span>
        <WorkflowBadge status={workflowStatus} />
        {selectedId ? (
          <span className="text-[10px] mono text-muted-foreground">ID {selectedId.slice(0, 8)}…</span>
        ) : (
          <span className="text-[10px] mono text-amber-800">Unsaved new observation</span>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] gap-4">
        <Card className="p-4 space-y-4">
          {/* Step 1 fields */}
          <div className={cn("space-y-3", step !== 1 && "opacity-90")}>
            <div className="text-[10px] mono uppercase font-semibold text-foreground border-b border-border pb-1">
              Step 1 — Auditor details {canEditStep1 ? "(editable)" : "(read-only)"}
            </div>
            <Field label="1. Title" required>
              <input
                className={inputCls}
                disabled={!canEditStep1}
                value={form.title}
                onChange={(e) => setField("title", e.target.value)}
              />
            </Field>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <Field label="2. Area">
                <input
                  className={inputCls}
                  disabled={!canEditStep1}
                  value={form.area}
                  onChange={(e) => setField("area", e.target.value)}
                  placeholder="e.g. Billing / CRM"
                />
              </Field>
              <Field label="3. Risk category">
                <input
                  className={inputCls}
                  disabled={!canEditStep1}
                  value={form.risk_category}
                  onChange={(e) => setField("risk_category", e.target.value)}
                />
              </Field>
              <Field label="4. Risk rating">
                <select
                  className={inputCls}
                  disabled={!canEditStep1}
                  value={form.risk_rating}
                  onChange={(e) => setField("risk_rating", e.target.value)}
                >
                  {["Critical", "High", "Medium", "Low"].map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="5. Point type">
                <select
                  className={inputCls}
                  disabled={!canEditStep1}
                  value={form.point_type}
                  onChange={(e) => setField("point_type", e.target.value)}
                >
                  {["New", "Repeat", "Closed", "Open"].map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </Field>
            </div>

            <div className="rounded border border-border bg-secondary/20 p-3 space-y-3">
              <div className="text-[10px] mono uppercase text-muted-foreground">
                Group Unique observation tag
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  disabled={!canEditStep1}
                  checked={Boolean(form.is_unique_candidate)}
                  onChange={(e) => setField("is_unique_candidate", e.target.checked)}
                />
                Mark as Unique observation candidate
              </label>
              <Field label="Unique theme">
                <input
                  className={inputCls}
                  list="unique-theme-catalog"
                  disabled={!canEditStep1}
                  value={form.unique_theme || ""}
                  onChange={(e) => setField("unique_theme", e.target.value)}
                  placeholder="e.g. Open Exposure / Billing related issues"
                />
                <datalist id="unique-theme-catalog">
                  {uniqueThemes.map((t) => (
                    <option key={t} value={t} />
                  ))}
                </datalist>
              </Field>
              <div className="flex flex-wrap gap-2">
                <SecondaryButton
                  type="button"
                  disabled={
                    !canEditStep1 || promoting || !selectedId || !form.unique_theme?.trim()
                  }
                  onClick={promoteToUniqueRegistry}
                >
                  <Link2 size={12} />
                  {promoting ? "Promoting…" : "Push to Unique registry"}
                </SecondaryButton>
                {form.unique_pack_item_id ? (
                  <span className="text-[10px] mono text-muted-foreground self-center">
                    Linked {form.unique_pack_item_id}
                  </span>
                ) : null}
                <SecondaryButton as={Link} to="/reporting/unique-observations" className="ml-auto">
                  Open Unique registry
                </SecondaryButton>
              </div>
            </div>

            <Field label="6. Background" required>
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.background}
                onChange={(e) => setField("background", e.target.value)}
                rows={3}
              />
            </Field>
            <Field label="7. Observation" required>
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.observation}
                onChange={(e) => setField("observation", e.target.value)}
                rows={4}
              />
            </Field>

            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="text-[10px] mono uppercase text-muted-foreground">8. Observation table</div>
                <label className="flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    disabled={!canEditStep1}
                    checked={form.include_table}
                    onChange={(e) => setField("include_table", e.target.checked)}
                  />
                  Include table
                </label>
              </div>
              {form.include_table && (
                <>
                  <Field label="Table amount note">
                    <input
                      className={inputCls}
                      disabled={!canEditStep1}
                      value={form.table_amount_note}
                      onChange={(e) => setField("table_amount_note", e.target.value)}
                    />
                  </Field>
                  <TableEditor
                    table={form.observation_table}
                    disabled={!canEditStep1}
                    onChange={(t) => setField("observation_table", t)}
                  />
                </>
              )}
            </div>

            <Field label="9. Footnotes under table">
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.observation_footnotes}
                onChange={(e) => setField("observation_footnotes", e.target.value)}
                rows={2}
              />
            </Field>
            <Field label="10. Root Cause">
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.root_cause}
                onChange={(e) => setField("root_cause", e.target.value)}
                rows={3}
              />
            </Field>
            <Field label="11. Implication">
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.implication_risk}
                onChange={(e) => setField("implication_risk", e.target.value)}
                rows={3}
              />
            </Field>
            <Field label="12. Recommendation">
              <textarea
                className={areaCls}
                disabled={!canEditStep1}
                value={form.recommendation}
                onChange={(e) => setField("recommendation", e.target.value)}
                rows={4}
              />
            </Field>
            <Field label="13. Target Date">
              <input
                type="date"
                className={inputCls}
                disabled={!canEditStep1 && !canEditStep2}
                value={toDateInputValue(form.management_response.target_date)}
                onChange={(e) => setMr("target_date", e.target.value)}
              />
            </Field>
            <Field label="14. Owner email (for reminders)" required>
              <input
                type="email"
                className={inputCls}
                disabled={!canEditStep1}
                value={form.management_response.owner_email || ""}
                onChange={(e) => setMr("owner_email", e.target.value)}
                placeholder="owner@company.com"
              />
            </Field>
            {canEditStep1 && users.length > 0 && (
              <Field label="Or pick user">
                <select
                  className={inputCls}
                  value={form.management_response.owner_email || ""}
                  onChange={(e) => onOwnerUserPick(e.target.value)}
                >
                  <option value="">Select user…</option>
                  {users.map((u) => (
                    <option key={u.email || u.id} value={u.email || ""}>
                      {(u.name || u.email) + (u.email ? ` · ${u.email}` : "")}
                    </option>
                  ))}
                </select>
              </Field>
            )}

            {step === 1 && (
              <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                <SecondaryButton type="button" disabled={saving} onClick={saveDraftStep1}>
                  <Save size={14} /> {savingMode === "draft" ? "Saving…" : "Save as Draft"}
                </SecondaryButton>
                <PrimaryButton type="button" disabled={saving} onClick={sendToManagement}>
                  <Send size={14} /> {savingMode === "sent_to_management" ? "Sending…" : "Send to Management"}
                </PrimaryButton>
                <PrimaryButton type="button" disabled title="Available only in Step 3">
                  <CheckCircle2 size={14} /> Save Observation
                </PrimaryButton>
              </div>
            )}
          </div>

          {/* Step 2 fields */}
          <div className={cn("space-y-3 border-t border-border pt-4", step < 2 && "opacity-50")}>
            <div className="text-[10px] mono uppercase font-semibold text-foreground">
              Step 2 — Management response {canEditStep2 ? "(editable)" : step < 2 ? "(locked until sent)" : "(read-only)"}
            </div>
            <Field label="1. Incident Fix">
              <textarea
                className={areaCls}
                disabled={!canEditStep2}
                value={form.management_response.incident_fix}
                onChange={(e) => setMr("incident_fix", e.target.value)}
                rows={3}
              />
            </Field>
            <Field label="2. Systemic Fix">
              <textarea
                className={areaCls}
                disabled={!canEditStep2}
                value={form.management_response.systemic_fix}
                onChange={(e) => setMr("systemic_fix", e.target.value)}
                rows={3}
              />
            </Field>
            <Field label="3. Person Responsible">
              <input
                className={inputCls}
                disabled={!canEditStep2}
                value={form.management_response.person_responsible}
                onChange={(e) => setMr("person_responsible", e.target.value)}
              />
            </Field>
            <Field label="4. Owner email" required>
              <input
                type="email"
                className={inputCls}
                disabled={!canEditStep2 && !canEditStep1}
                value={form.management_response.owner_email || ""}
                onChange={(e) => setMr("owner_email", e.target.value)}
                placeholder="owner@company.com"
              />
            </Field>
            {users.length > 0 && (
              <Field label="Or pick user">
                <select
                  className={inputCls}
                  disabled={!canEditStep2 && !canEditStep1}
                  value={form.management_response.owner_email || ""}
                  onChange={(e) => onOwnerUserPick(e.target.value)}
                >
                  <option value="">Select user…</option>
                  {users.map((u) => (
                    <option key={u.email || u.id} value={u.email || ""}>
                      {(u.name || u.email) + (u.email ? ` · ${u.email}` : "")}
                    </option>
                  ))}
                </select>
              </Field>
            )}
            <Field label="5. Target date (action plan)">
              <input
                type="date"
                className={inputCls}
                disabled={!canEditStep2}
                value={toDateInputValue(form.management_response.target_date)}
                onChange={(e) => setMr("target_date", e.target.value)}
              />
            </Field>

            {step === 2 && (
              <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
                <SecondaryButton type="button" disabled={saving} onClick={saveDraftStep2}>
                  <Save size={14} /> {saving && savingMode === "sent_to_management" ? "Saving…" : "Save as Draft"}
                </SecondaryButton>
                <PrimaryButton type="button" disabled={saving} onClick={sendBackToAuditor}>
                  <Send size={14} />
                  {savingMode === "returned_to_auditor" ? "Sending…" : "Send to Auditor"}
                </PrimaryButton>
                <PrimaryButton type="button" disabled title="Available only in Step 3">
                  <CheckCircle2 size={14} /> Save Observation
                </PrimaryButton>
              </div>
            )}
          </div>

          {/* Step 3 */}
          <div className={cn("space-y-3 border-t border-border pt-4", step < 3 && "opacity-50")}>
            <div className="text-[10px] mono uppercase font-semibold text-foreground">
              Step 3 — Final save & downloads {canEditStep3 || isFinalized ? "" : "(locked)"}
            </div>
            {(step >= 3 || actionTaskId) && (
              <div className="rounded border border-border bg-secondary/30 px-3 py-2 space-y-2">
                <div className="text-[10px] mono uppercase text-muted-foreground">Closure / action plan</div>
                <div className="flex flex-wrap items-center gap-3 text-sm">
                  <span>
                    Status:{" "}
                    <span className="mono uppercase">
                      {actionPlanStatus === "closed" ? "Closed" : "Open"}
                    </span>
                  </span>
                  {actionTaskId ? (
                    <Link
                      to={`/tasks/${actionTaskId}`}
                      className="inline-flex items-center gap-1 text-primary mono text-xs hover:underline"
                    >
                      <Link2 size={12} /> {actionTaskId}
                    </Link>
                  ) : (
                    <span className="text-xs text-muted-foreground">No task linked yet</span>
                  )}
                  {actionPlanStatus !== "closed" && selectedId && (
                    <SecondaryButton
                      type="button"
                      disabled={closingPlan || step < 3}
                      onClick={closeActionPlan}
                    >
                      <Lock size={12} /> {closingPlan ? "Closing…" : "Close action plan"}
                    </SecondaryButton>
                  )}
                </div>
              </div>
            )}
            {!isEditMode && (
            <Field label="Add to observation library of report" required>
              <select
                className={inputCls}
                disabled={!finalSaveEnabled && !isFinalized}
                value={targetReportId}
                onChange={(e) => setTargetReportId(e.target.value)}
              >
                <option value="">Select report…</option>
                {reportOptions.map((r) => (
                  <option key={r.id} value={r.id}>
                    {(r.title || r.filename || r.id) + (r.entity ? ` · ${r.entity}` : "")}
                  </option>
                ))}
              </select>
            </Field>
            )}
            <p className="text-xs text-muted-foreground">
              {isEditMode
                ? "Final Save writes this observation onto the uploaded report you are editing."
                : "Final Save is available only in Step 3 after management returns the observation."}
            </p>
            <div className="flex flex-wrap gap-2">
              <PrimaryButton type="button" disabled={!finalSaveEnabled || saving} onClick={finalSave}>
                <CheckCircle2 size={14} />
                {savingMode === "finalized" ? "Saving…" : isFinalized ? "Already saved" : "Save Observation"}
              </PrimaryButton>
              <SecondaryButton
                type="button"
                disabled={step < 3}
                onClick={() => setPreviewOpen(true)}
              >
                <Eye size={14} /> Preview
              </SecondaryButton>
              <SecondaryButton
                type="button"
                disabled={!selectedId || (!isFinalized && step < 3)}
                onClick={() => downloadExport("pdf")}
              >
                <Download size={14} /> PDF
              </SecondaryButton>
              <SecondaryButton
                type="button"
                disabled={!selectedId || (!isFinalized && step < 3)}
                onClick={() => downloadExport("docx")}
              >
                <FileText size={14} /> Word
              </SecondaryButton>
              <SecondaryButton
                type="button"
                disabled={!selectedId || (!isFinalized && step < 3)}
                onClick={() => downloadExport("png")}
              >
                <ImageIcon size={14} /> Image
              </SecondaryButton>
            </div>
          </div>
        </Card>

        <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
          <DialogContent className="max-w-[96vw] w-[1100px] max-h-[92vh] overflow-y-auto p-0 gap-0">
            <DialogHeader className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <DialogTitle className="text-base">Observation preview</DialogTitle>
              <DialogDescription className="text-xs">
                Final slide layout before save and download.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <ObservationSlidePreview
                observation={preview}
                slideNo={
                  items.length
                    ? selectedId
                      ? items.findIndex((o) => o.id === selectedId) + 1
                      : items.length + 1
                    : 1
                }
              />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-4 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live slide output
          </div>
          <ObservationSlidePreview
            observation={preview}
            slideNo={items.length ? (selectedId ? items.findIndex((o) => o.id === selectedId) + 1 : items.length + 1) : 1}
          />

          <Card className="p-0 overflow-hidden">
            <CardHeader
              eyebrow="Library"
              title="Workflow queue"
              right={<span className="text-[10px] mono">{loadingList ? "…" : items.length}</span>}
            />
            <div className="max-h-64 overflow-y-auto divide-y divide-border">
              {items.map((obs, idx) => (
                <div
                  key={obs.id}
                  className={cn(
                    "flex items-start gap-2 px-3 py-2 hover:bg-secondary/40",
                    selectedId === obs.id && "bg-secondary/60",
                  )}
                >
                  <button type="button" className="flex-1 min-w-0 text-left" onClick={() => loadIntoForm(obs)}>
                    <div className="text-xs mono text-warn flex items-center gap-2">
                      <span>#{idx + 1}</span>
                      <WorkflowBadge status={obs.workflow_status} />
                    </div>
                    <div className="text-sm font-medium truncate">{obs.title || "Untitled"}</div>
                    <div className="text-[10px] text-muted-foreground">
                      {[obs.risk_category, obs.risk_rating, obs.point_type].filter(Boolean).join(" · ")}
                    </div>
                  </button>
                  <SecondaryButton type="button" onClick={() => remove(obs)} title="Delete">
                    <Trash2 size={12} />
                  </SecondaryButton>
                </div>
              ))}
              {!loadingList && !items.length && (
                <div className="px-4 py-8 text-sm text-center text-muted-foreground">
                  No observations yet — complete Step 1 and save as draft.
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
