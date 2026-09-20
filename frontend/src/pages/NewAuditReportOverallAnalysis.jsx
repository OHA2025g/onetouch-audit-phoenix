import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import OverallAnalysisSlidePreview from "@/components/OverallAnalysisSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw, Save, CheckCircle2, Plus, Minus } from "lucide-react";

const EMPTY_ROW = {
  area: "",
  high: "-",
  medium: "-",
  low: "-",
  recommendatory: "-",
  informative: "-",
  people: "-",
  process: "-",
  system: "-",
  slide_ref: "",
};

const EMPTY = { slide_no: 11, note: "", rows: [] };

const METRIC_COLS = [
  { key: "high", label: "High" },
  { key: "medium", label: "Med" },
  { key: "low", label: "Low" },
  { key: "recommendatory", label: "Rec" },
  { key: "informative", label: "Inf" },
  { key: "people", label: "People" },
  { key: "process", label: "Process" },
  { key: "system", label: "System" },
];

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportOverallAnalysis() {
  const { isEditMode, withReportId, hubPath, apiParams, savePayload, backToReportPath } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const updateRow = (index, key, value) => {
    setFields((f) => ({
      ...f,
      rows: (f.rows || []).map((row, i) => (i === index ? { ...row, [key]: value } : row)),
    }));
  };

  const addRow = () => {
    setFields((f) => ({
      ...f,
      rows: [...(f.rows || []), { ...EMPTY_ROW }],
    }));
  };

  const removeRow = (index) => {
    setFields((f) => ({
      ...f,
      rows: (f.rows || []).filter((_, i) => i !== index),
    }));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/overall-analysis", { params: apiParams });
      setFields({
        slide_no: data.overall_analysis_fields?.slide_no || 11,
        note: data.overall_analysis_fields?.note || "",
        rows: data.overall_analysis_fields?.rows || [],
      });
      setAuditor(data.auditor || "N.A. Shah Associates LLP");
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
      await api.post("/audit-observations/manual/overall-analysis", savePayload({
        overall_analysis_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Overall analysis saved to report" : "Overall analysis saved as draft");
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
      await api.post("/audit-observations/manual/overall-analysis", savePayload({
        overall_analysis_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Overall analysis added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2 py-1.5 text-xs";
  const areaCls = `${inputCls} resize-y min-h-[2.5rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-overall-analysis">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Overall analysis"
        subtitle="Area-wise Risk Rating and Root Cause counts with slide references — Total row auto-calculated in preview"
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
        <Card className="p-4 space-y-4">
          <Field label="Slide no.">
            <input
              className={inputCls}
              type="number"
              disabled={loading}
              value={fields.slide_no ?? 11}
              onChange={(e) => setFields((f) => ({ ...f, slide_no: Number(e.target.value) || 11 }))}
            />
          </Field>

          <div className="text-[10px] mono uppercase text-muted-foreground">
            Area rows (use - for zero counts)
          </div>
          <div className="space-y-2 overflow-x-auto max-h-[52vh] overflow-y-auto pr-1">
            <div className="grid grid-cols-[minmax(10rem,1.4fr)_repeat(8,3.2rem)_4.5rem_auto] gap-1.5 text-[9px] mono uppercase text-muted-foreground min-w-[860px] sticky top-0 bg-card py-1 z-10">
              <span>Area</span>
              {METRIC_COLS.map((c) => (
                <span key={c.key}>{c.label}</span>
              ))}
              <span>Slides</span>
              <span />
            </div>
            {(fields.rows || []).map((row, i) => (
              <div
                key={`row-${i}`}
                className="grid grid-cols-[minmax(10rem,1.4fr)_repeat(8,3.2rem)_4.5rem_auto] gap-1.5 items-start min-w-[860px]"
              >
                <textarea
                  className={areaCls}
                  rows={2}
                  disabled={loading}
                  value={row.area || ""}
                  onChange={(e) => updateRow(i, "area", e.target.value)}
                />
                {METRIC_COLS.map((c) => (
                  <input
                    key={c.key}
                    className={inputCls}
                    disabled={loading}
                    value={row[c.key] ?? "-"}
                    onChange={(e) => updateRow(i, c.key, e.target.value)}
                  />
                ))}
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.slide_ref || ""}
                  onChange={(e) => updateRow(i, "slide_ref", e.target.value)}
                  placeholder="14-21"
                />
                <SecondaryButton
                  type="button"
                  disabled={loading || fields.rows.length <= 1}
                  onClick={() => removeRow(i)}
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
          </div>
          <SecondaryButton type="button" disabled={loading} onClick={addRow}>
            <Plus size={12} /> Add area
          </SecondaryButton>

          <Field label="Note">
            <textarea
              className={areaCls}
              rows={3}
              disabled={loading}
              value={fields.note}
              onChange={(e) => setFields((f) => ({ ...f, note: e.target.value }))}
            />
          </Field>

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
              <Eye size={14} /> Preview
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
              <DialogTitle className="text-base">Overall analysis preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style Risk Rating and Root Cause summary by area with auto Total.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <OverallAnalysisSlidePreview fields={fields} auditor={auditor} slideNo={fields.slide_no || 11} />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live overall analysis slide
          </div>
          <OverallAnalysisSlidePreview fields={fields} auditor={auditor} slideNo={fields.slide_no || 11} />
        </div>
      </div>
    </div>
  );
}
