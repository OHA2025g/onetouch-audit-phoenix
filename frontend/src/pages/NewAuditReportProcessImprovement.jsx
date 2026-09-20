import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import ProcessImprovementSlidePreview from "@/components/ProcessImprovementSlidePreview";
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
  slide_title: "Process Improvement Opportunities",
  slide_no: 20,
  area: "",
  risk_rating: "Recommendatory",
  new_repeat: "New",
  headline: "",
  background: "",
  recommendation: "",
  management_response: "",
  person_responsible: "",
  target_date: "",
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

export default function NewAuditReportProcessImprovement() {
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

  const updateItem = (key, value) => {
    setFields((f) => {
      const list = [...(f.items || [])];
      while (list.length <= itemIdx) {
        list.push({ ...EMPTY_ITEM });
      }
      list[itemIdx] = { ...list[itemIdx], [key]: value };
      return { ...f, items: list };
    });
  };

  const addItem = () => {
    const newIdx = (fields.items || []).length;
    setFields((f) => ({
      ...f,
      items: [
        ...(f.items || []),
        { ...EMPTY_ITEM, slide_no: 20 + (f.items || []).length },
      ],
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
      const { data } = await api.get("/audit-observations/manual/process-improvement", { params: apiParams });
      setFields({ items: (data.process_improvement_fields?.items?.length ? data.process_improvement_fields.items : [{ ...EMPTY_ITEM }]) });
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
      await api.post("/audit-observations/manual/process-improvement", savePayload({
        process_improvement_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Process Improvement Opportunities saved to report" : "Process Improvement Opportunities saved as draft");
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
      await api.post("/audit-observations/manual/process-improvement", savePayload({
        process_improvement_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Process Improvement Opportunities added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2.5 py-2 text-sm";
  const areaCls = `${inputCls} resize-y min-h-[4rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-process-improvement">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Process Improvement Opportunities"
        subtitle="Recommendatory slides — Area, Audit Remarks (Background + Recommendation), and Management response"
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

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)] gap-4">
        <Card className="p-4 space-y-4">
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
            <SecondaryButton
              type="button"
              disabled={loading || items.length <= 1}
              onClick={removeItem}
            >
              <Minus size={12} /> Remove
            </SecondaryButton>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Field label="Slide title">
              <input
                className={inputCls}
                disabled={loading}
                value={item.slide_title || ""}
                onChange={(e) => updateItem("slide_title", e.target.value)}
              />
            </Field>
            <Field label="Slide no.">
              <input
                className={inputCls}
                type="number"
                disabled={loading}
                value={item.slide_no ?? 20}
                onChange={(e) => updateItem("slide_no", Number(e.target.value) || 20)}
              />
            </Field>
            <Field label="Area">
              <input
                className={inputCls}
                disabled={loading}
                value={item.area || ""}
                onChange={(e) => updateItem("area", e.target.value)}
              />
            </Field>
            <Field label="Risk rating">
              <select
                className={inputCls}
                disabled={loading}
                value={item.risk_rating || "Recommendatory"}
                onChange={(e) => updateItem("risk_rating", e.target.value)}
              >
                {RISK_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="New / Repeat">
              <select
                className={inputCls}
                disabled={loading}
                value={item.new_repeat || "New"}
                onChange={(e) => updateItem("new_repeat", e.target.value)}
              >
                {NR_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {opt}
                  </option>
                ))}
              </select>
            </Field>
          </div>

          <Field label="Headline (Audit Remarks)">
            <textarea
              className={areaCls}
              rows={2}
              disabled={loading}
              value={item.headline || ""}
              onChange={(e) => updateItem("headline", e.target.value)}
            />
          </Field>
          <Field label="Background">
            <textarea
              className={areaCls}
              rows={4}
              disabled={loading}
              value={item.background || ""}
              onChange={(e) => updateItem("background", e.target.value)}
            />
          </Field>
          <Field label="Recommendation">
            <textarea
              className={areaCls}
              rows={4}
              disabled={loading}
              value={item.recommendation || ""}
              onChange={(e) => updateItem("recommendation", e.target.value)}
            />
          </Field>
          <Field label="Management response">
            <textarea
              className={areaCls}
              rows={4}
              disabled={loading}
              value={item.management_response || ""}
              onChange={(e) => updateItem("management_response", e.target.value)}
            />
          </Field>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Field label="Person Responsible">
              <input
                className={inputCls}
                disabled={loading}
                value={item.person_responsible || ""}
                onChange={(e) => updateItem("person_responsible", e.target.value)}
              />
            </Field>
            <Field label="Target date">
              <input
                className={inputCls}
                disabled={loading}
                value={item.target_date || ""}
                onChange={(e) => updateItem("target_date", e.target.value)}
                placeholder="30-06-26"
              />
            </Field>
          </div>

          <Field label="Auditor">
            <input className={inputCls} disabled={loading} value={auditor} onChange={(e) => setAuditor(e.target.value)} />
          </Field>

          {!isEditMode && (
          <Field label="Add to report library">
            <select
              className={inputCls}
              disabled={loading || saving}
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
              <DialogTitle className="text-base">Process Improvement Opportunities preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style recommendatory slides with Area / Audit Remarks / Management response.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20 space-y-6">
              {(fields.items || []).map((it, i) => (
                <ProcessImprovementSlidePreview
                  key={`dlg-${i}`}
                  item={it}
                  auditor={auditor}
                  slideNo={it.slide_no || 20 + i}
                />
              ))}
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live PIO slide
          </div>
          <ProcessImprovementSlidePreview
            item={item}
            auditor={auditor}
            slideNo={item.slide_no || 20}
          />
        </div>
      </div>
    </div>
  );
}
