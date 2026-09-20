import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import OutstandingCustomerSlidePreview from "@/components/OutstandingCustomerSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw, Save, CheckCircle2, Plus, Minus } from "lucide-react";

const EMPTY_ITEM = {
  slide_title: "Outstanding customer due",
  slide_no: 21,
  risk_rating: "Informative",
  new_repeat: "Repeat",
  background: "",
  information: "",
  ageing_unit: "(₹ in crores)",
  ageing_rows: [
    { ageing: "", amount: "", pct: "", emphasis: false },
    { ageing: "Total", amount: "", pct: "", emphasis: true },
  ],
  notes: [""],
  top_customers: [{ unit_no: "", customer_name: "", amount: "", remarks: "" }],
  annexure_note: "",
};

const EMPTY = { items: [] };
const RISK_OPTIONS = ["High", "Medium", "Low", "Recommendatory", "Informative"];
const NR_OPTIONS = ["New", "Repeat"];

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportOutstandingCustomer() {
  const { isEditMode, withReportId, hubPath, apiParams, savePayload, backToReportPath } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [itemIdx, setItemIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const items = fields.items || [];
  const item = items[itemIdx] || { ...EMPTY_ITEM };

  const patchItem = (patch) => {
    setFields((f) => {
      const list = [...(f.items || [])];
      while (list.length <= itemIdx) {
        list.push({ ...EMPTY_ITEM });
      }
      list[itemIdx] = { ...list[itemIdx], ...patch };
      return { ...f, items: list };
    });
  };

  const updateItem = (key, value) => patchItem({ [key]: value });

  const updateAgeing = (index, key, value) => {
    const rows = [...(item.ageing_rows || [])];
    rows[index] = { ...rows[index], [key]: value };
    if (key === "ageing") {
      rows[index].emphasis = String(value || "").toLowerCase() === "total";
    }
    patchItem({ ageing_rows: rows });
  };

  const updateNote = (index, value) => {
    const notes = [...(item.notes || [])];
    notes[index] = value;
    patchItem({ notes });
  };

  const updateCustomer = (index, key, value) => {
    const rows = [...(item.top_customers || [])];
    rows[index] = { ...rows[index], [key]: value };
    patchItem({ top_customers: rows });
  };

  const addItem = () => {
    const newIdx = (fields.items || []).length;
    setFields((f) => ({
      ...f,
      items: [...(f.items || []), { ...EMPTY_ITEM, slide_no: 21 + (f.items || []).length }],
    }));
    setItemIdx(newIdx);
  };

  const removeItem = () => {
    setFields((f) => {
      const next = (f.items || []).filter((_, i) => i !== itemIdx);
      return { ...f, items: next.length ? next : [{ ...EMPTY_ITEM }] };
    });
    setItemIdx((idx) => Math.max(0, idx - 1));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/outstanding-customer", { params: apiParams });
      setFields({ items: (data.outstanding_customer_fields?.items?.length ? data.outstanding_customer_fields.items : [{ ...EMPTY_ITEM }]) });
      setAuditor(data.auditor || "N.A. Shah Associates LLP");
      setItemIdx(0);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not load section"));
    }
    try {
      const { data: reports } = await api.get("/audit-observations", { params: { limit: 100 } });
      const opts = (reports.items || []).filter(
        (r) => r.seed_key !== "seed:manual_observations_workspace",
      );
      setReportOptions(opts);
      setTargetReportId((prev) => prev || opts[0]?.id || "");
    } catch {
      /* report library optional */
    } finally {
      setLoading(false);
    }
  }, [apiParams]);

  useEffect(() => {
    load();
  }, [load]);

  const saveDraft = async () => {
    setSaving(true);
    try {
      await api.post("/audit-observations/manual/outstanding-customer", savePayload({
        outstanding_customer_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Outstanding customer due saved to report" : "Outstanding customer due saved as draft");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const saveToReport = async () => {
    if (!targetReportId) {
      toast.error("Choose a report library");
      return;
    }
    setSaving(true);
    try {
      await api.post("/audit-observations/manual/outstanding-customer", savePayload({
        outstanding_customer_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Outstanding customer due added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2.5 py-2 text-sm";
  const areaCls = `${inputCls} resize-y min-h-[3.5rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-outstanding-customer">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Outstanding customer due"
        subtitle="Informative ageing analysis and top customer outstanding details with CRM remarks"
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to={hubPath}>
              <ArrowLeft size={14} /> {isEditMode ? "Sections hub" : "New Audit Report"}
            </SecondaryButton>
            <SecondaryButton type="button" onClick={load} disabled={loading}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
          </div>
        }
      />

      <NewAuditReportSectionNav />

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)] gap-4">
        <Card className="p-4 space-y-4 max-h-[78vh] overflow-y-auto">
          <div className="flex flex-wrap gap-2 items-center">
            {items.map((it, i) => (
              <SecondaryButton
                key={`tab-${i}`}
                type="button"
                disabled={loading}
                onClick={() => setItemIdx(i)}
                className={itemIdx === i ? "border-warn text-warn" : ""}
              >
                Item {i + 1}
                {it.slide_no ? ` · Slide ${it.slide_no}` : ""}
              </SecondaryButton>
            ))}
            <SecondaryButton type="button" disabled={loading} onClick={addItem}>
              <Plus size={12} /> Add item
            </SecondaryButton>
            <SecondaryButton type="button" disabled={loading || items.length <= 1} onClick={removeItem}>
              <Minus size={12} /> Remove
            </SecondaryButton>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Field label="Slide title">
              <input className={inputCls} disabled={loading} value={item.slide_title || ""} onChange={(e) => updateItem("slide_title", e.target.value)} />
            </Field>
            <Field label="Slide no.">
              <input className={inputCls} type="number" disabled={loading} value={item.slide_no ?? 21} onChange={(e) => updateItem("slide_no", Number(e.target.value) || 21)} />
            </Field>
            <Field label="Risk rating">
              <select className={inputCls} disabled={loading} value={item.risk_rating || "Informative"} onChange={(e) => updateItem("risk_rating", e.target.value)}>
                {RISK_OPTIONS.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </Field>
            <Field label="New / Repeat">
              <select className={inputCls} disabled={loading} value={item.new_repeat || "Repeat"} onChange={(e) => updateItem("new_repeat", e.target.value)}>
                {NR_OPTIONS.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </Field>
          </div>

          <Field label="Background">
            <textarea className={areaCls} rows={3} disabled={loading} value={item.background || ""} onChange={(e) => updateItem("background", e.target.value)} />
          </Field>
          <Field label="Information">
            <textarea className={areaCls} rows={3} disabled={loading} value={item.information || ""} onChange={(e) => updateItem("information", e.target.value)} />
          </Field>
          <Field label="Ageing unit label">
            <input className={inputCls} disabled={loading} value={item.ageing_unit || ""} onChange={(e) => updateItem("ageing_unit", e.target.value)} />
          </Field>

          <div className="text-[10px] mono uppercase text-muted-foreground">Ageing analysis</div>
          <div className="space-y-2">
            {(item.ageing_rows || []).map((row, i) => (
              <div key={`age-${i}`} className="grid grid-cols-[1.2fr_0.8fr_0.8fr_auto] gap-2">
                <input className={inputCls} disabled={loading} value={row.ageing || ""} onChange={(e) => updateAgeing(i, "ageing", e.target.value)} placeholder="0-365" />
                <input className={inputCls} disabled={loading} value={row.amount || ""} onChange={(e) => updateAgeing(i, "amount", e.target.value)} placeholder="Amount" />
                <input className={inputCls} disabled={loading} value={row.pct || ""} onChange={(e) => updateAgeing(i, "pct", e.target.value)} placeholder="%" />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.ageing_rows || []).length <= 1}
                  onClick={() => patchItem({ ageing_rows: (item.ageing_rows || []).filter((_, j) => j !== i) })}
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => patchItem({ ageing_rows: [...(item.ageing_rows || []), { ageing: "", amount: "", pct: "", emphasis: false }] })}
            >
              <Plus size={12} /> Add ageing row
            </SecondaryButton>
          </div>

          <div className="text-[10px] mono uppercase text-muted-foreground">Notes</div>
          <div className="space-y-2">
            {(item.notes || []).map((n, i) => (
              <div key={`note-${i}`} className="flex gap-2 items-start">
                <textarea className={areaCls} rows={2} disabled={loading} value={n || ""} onChange={(e) => updateNote(i, e.target.value)} />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.notes || []).length <= 1}
                  onClick={() => patchItem({ notes: (item.notes || []).filter((_, j) => j !== i) })}
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton type="button" disabled={loading} onClick={() => patchItem({ notes: [...(item.notes || []), ""] })}>
              <Plus size={12} /> Add note
            </SecondaryButton>
          </div>

          <div className="text-[10px] mono uppercase text-muted-foreground">Top customers</div>
          <div className="space-y-3">
            {(item.top_customers || []).map((row, i) => (
              <div key={`cust-${i}`} className="border border-border p-3 space-y-2">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                  <input className={inputCls} disabled={loading} value={row.unit_no || ""} onChange={(e) => updateCustomer(i, "unit_no", e.target.value)} placeholder="Unit no." />
                  <input className={inputCls} disabled={loading} value={row.customer_name || ""} onChange={(e) => updateCustomer(i, "customer_name", e.target.value)} placeholder="Customer name" />
                  <input className={inputCls} disabled={loading} value={row.amount || ""} onChange={(e) => updateCustomer(i, "amount", e.target.value)} placeholder="₹ crores" />
                </div>
                <textarea className={areaCls} rows={3} disabled={loading} value={row.remarks || ""} onChange={(e) => updateCustomer(i, "remarks", e.target.value)} placeholder="CRM remarks" />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.top_customers || []).length <= 1}
                  onClick={() => patchItem({ top_customers: (item.top_customers || []).filter((_, j) => j !== i) })}
                >
                  <Minus size={12} /> Remove customer
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => patchItem({ top_customers: [...(item.top_customers || []), { unit_no: "", customer_name: "", amount: "", remarks: "" }] })}
            >
              <Plus size={12} /> Add customer
            </SecondaryButton>
          </div>

          <Field label="Annexure note">
            <input className={inputCls} disabled={loading} value={item.annexure_note || ""} onChange={(e) => updateItem("annexure_note", e.target.value)} />
          </Field>
          <Field label="Auditor">
            <input className={inputCls} disabled={loading} value={auditor} onChange={(e) => setAuditor(e.target.value)} />
          </Field>
          {!isEditMode && (
          <Field label="Add to report library">
            <select className={inputCls} disabled={loading || saving} value={targetReportId} onChange={(e) => setTargetReportId(e.target.value)}>
              <option value="">Select report…</option>
              {reportOptions.map((r) => (
                <option key={r.id} value={r.id}>
                  {(r.title || r.filename || r.id) + (r.entity ? ` · ${r.entity}` : "")}
                </option>
              ))}
            </select>
          </Field>
          )}

          <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
            <SecondaryButton type="button" disabled={saving || loading} onClick={saveDraft}>
              <Save size={14} /> {saving ? "Saving…" : (isEditMode ? "Save" : "Save as Draft")}
            </SecondaryButton>
            <SecondaryButton type="button" disabled={loading} onClick={() => setPreviewOpen(true)}>
              <Eye size={14} /> Preview all
            </SecondaryButton>
            {!isEditMode && (
            <PrimaryButton type="button" disabled={saving || loading} onClick={saveToReport}>
              <CheckCircle2 size={14} /> Save to Report Library
            </PrimaryButton>
            )}
          </div>
        </Card>

        <Dialog open={previewOpen} onOpenChange={setPreviewOpen}>
          <DialogContent className="max-w-[96vw] w-[1100px] max-h-[92vh] overflow-y-auto p-0 gap-0">
            <DialogHeader className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <DialogTitle className="text-base">Outstanding customer due preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 Informative slide with ageing analysis and top customer outstanding.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20 space-y-6">
              {(fields.items || []).map((it, i) => (
                <OutstandingCustomerSlidePreview key={`dlg-${i}`} item={it} auditor={auditor} slideNo={it.slide_no || 21 + i} />
              ))}
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live outstanding customer slide
          </div>
          <OutstandingCustomerSlidePreview item={item} auditor={auditor} slideNo={item.slide_no || 21} />
        </div>
      </div>
    </div>
  );
}
