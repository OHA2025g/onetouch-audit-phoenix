import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import SamplingSlidePreview from "@/components/SamplingSlidePreview";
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
  sr_no: "",
  area: "",
  checkpoint: "",
  pop_count: "-",
  pop_value: "-",
  sample_count: "-",
  sample_value: "-",
  cov_count: "-",
  cov_value: "-",
};

const EMPTY = { note: "", pages: [] };

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportSampling() {
  const { isEditMode, withReportId, hubPath, apiParams, savePayload, backToReportPath } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [pageIdx, setPageIdx] = useState(0);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const pages = fields.pages || [];
  const page = pages[pageIdx] || { label: "", slide_no: 6 + pageIdx, rows: [] };

  const updatePageMeta = (key, value) => {
    setFields((f) => ({
      ...f,
      pages: (f.pages || []).map((p, i) => (i === pageIdx ? { ...p, [key]: value } : p)),
    }));
  };

  const updateRow = (index, key, value) => {
    setFields((f) => ({
      ...f,
      pages: (f.pages || []).map((p, pi) => {
        if (pi !== pageIdx) return p;
        return {
          ...p,
          rows: (p.rows || []).map((row, ri) => (ri === index ? { ...row, [key]: value } : row)),
        };
      }),
    }));
  };

  const addRow = () => {
    setFields((f) => ({
      ...f,
      pages: (f.pages || []).map((p, pi) =>
        pi === pageIdx ? { ...p, rows: [...(p.rows || []), { ...EMPTY_ROW }] } : p,
      ),
    }));
  };

  const removeRow = (index) => {
    setFields((f) => ({
      ...f,
      pages: (f.pages || []).map((p, pi) => {
        if (pi !== pageIdx) return p;
        return { ...p, rows: (p.rows || []).filter((_, ri) => ri !== index) };
      }),
    }));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/sampling", { params: apiParams });
      setFields({
        note: data.sampling_fields?.note || "",
        pages: data.sampling_fields?.pages?.length ? data.sampling_fields.pages : [],
      });
      setAuditor(data.auditor || "N.A. Shah Associates LLP");
      setPageIdx(0);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not load Audit scope and sampling summary"));
    }
    try {
      const { data: reports } = await api.get("/audit-observations", { params: { limit: 100 } });
      const opts = (reports.items || []).filter(
        (r) => r.seed_key !== "seed:manual_observations_workspace",
      );
      setReportOptions(opts);
      setTargetReportId((prev) => prev || opts[0]?.id || "");
    } catch {
      /* optional */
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
      await api.post("/audit-observations/manual/sampling", savePayload({
        sampling_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Audit scope and sampling summary saved to report" : "Audit scope and sampling summary saved as draft");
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
      await api.post("/audit-observations/manual/sampling", savePayload({
        sampling_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Sampling summary added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2 py-1.5 text-xs";
  const areaCls = `${inputCls} resize-y min-h-[3rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-sampling">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Audit scope and sampling summary"
        subtitle="4 Sample-5 slides — Population / Samples / % coverage by checkpoint (Revenue, RA bills, Statutory, Expenses, Finance)"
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
          <div className="flex flex-wrap gap-2">
            {pages.map((p, i) => (
              <SecondaryButton
                key={`tab-${i}`}
                type="button"
                disabled={loading}
                onClick={() => setPageIdx(i)}
                className={pageIdx === i ? "border-warn text-warn" : ""}
              >
                Page {p.label || `${i + 1}/${pages.length}`}
              </SecondaryButton>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <Field label="Page label">
              <input
                className={inputCls}
                disabled={loading}
                value={page.label || ""}
                onChange={(e) => updatePageMeta("label", e.target.value)}
              />
            </Field>
            <Field label="Slide no.">
              <input
                className={inputCls}
                disabled={loading}
                type="number"
                value={page.slide_no ?? ""}
                onChange={(e) => updatePageMeta("slide_no", Number(e.target.value) || 0)}
              />
            </Field>
          </div>

          <div className="text-[10px] mono uppercase text-muted-foreground">
            Checkpoints (leave Sr. No. / Area blank to continue a group)
          </div>
          <div className="space-y-2 overflow-x-auto max-h-[52vh] overflow-y-auto pr-1">
            <div className="grid grid-cols-[3rem_7rem_minmax(14rem,1.6fr)_3.5rem_4rem_3.5rem_4rem_3.5rem_3.5rem_auto] gap-1.5 text-[9px] mono uppercase text-muted-foreground min-w-[920px] sticky top-0 bg-card py-1 z-10">
              <span>Sr</span>
              <span>Area</span>
              <span>Checkpoint</span>
              <span>Pop #</span>
              <span>Pop ₹</span>
              <span>Samp #</span>
              <span>Samp ₹</span>
              <span>Cov #</span>
              <span>Cov ₹</span>
              <span />
            </div>
            {(page.rows || []).map((row, i) => (
              <div
                key={`row-${i}`}
                className="grid grid-cols-[3rem_7rem_minmax(14rem,1.6fr)_3.5rem_4rem_3.5rem_4rem_3.5rem_3.5rem_auto] gap-1.5 items-start min-w-[920px]"
              >
                <input className={inputCls} disabled={loading} value={row.sr_no || ""} onChange={(e) => updateRow(i, "sr_no", e.target.value)} />
                <input className={inputCls} disabled={loading} value={row.area || ""} onChange={(e) => updateRow(i, "area", e.target.value)} />
                <textarea
                  className={areaCls}
                  rows={2}
                  disabled={loading}
                  value={row.checkpoint || ""}
                  onChange={(e) => updateRow(i, "checkpoint", e.target.value)}
                />
                {["pop_count", "pop_value", "sample_count", "sample_value", "cov_count", "cov_value"].map((key) => (
                  <input
                    key={key}
                    className={inputCls}
                    disabled={loading}
                    value={row[key] ?? "-"}
                    onChange={(e) => updateRow(i, key, e.target.value)}
                  />
                ))}
                <SecondaryButton
                  type="button"
                  disabled={loading || (page.rows || []).length <= 1}
                  onClick={() => removeRow(i)}
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
          </div>
          <SecondaryButton type="button" disabled={loading} onClick={addRow}>
            <Plus size={12} /> Add checkpoint
          </SecondaryButton>

          <Field label="Note (applies to all pages)">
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
              <Eye size={14} /> Preview all pages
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
              <DialogTitle className="text-base">Sampling summary preview</DialogTitle>
              <DialogDescription className="text-xs">
                All four Sample-5 Audit scope and sampling summary slides.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20 space-y-6">
              {(fields.pages || []).map((p, i) => (
                <SamplingSlidePreview
                  key={`dlg-${i}`}
                  page={p}
                  note={fields.note}
                  auditor={auditor}
                  slideNo={p.slide_no || 6 + i}
                />
              ))}
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live sampling slide ({page.label || `${pageIdx + 1}`})
          </div>
          <SamplingSlidePreview
            page={page}
            note={fields.note}
            auditor={auditor}
            slideNo={page.slide_no || 6 + pageIdx}
          />
        </div>
      </div>
    </div>
  );
}
