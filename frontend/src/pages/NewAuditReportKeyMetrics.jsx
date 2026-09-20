import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import KeyMetricsSlidePreview from "@/components/KeyMetricsSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw, Save, CheckCircle2, Plus, Minus } from "lucide-react";

const EMPTY = {
  section_title: "Audit score",
  period_a_label: "",
  period_b_label: "",
  slide_no: 10,
  note: "",
  rows: [],
};

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportKeyMetrics() {
  const { isEditMode, hubPath, apiParams, savePayload, reportId } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [recomputing, setRecomputing] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const scoreSource = (fields.score_source || "").toLowerCase();
  const scoreBreakdown = fields.score_breakdown || {};

  const hydrateFields = (km) => ({
    section_title: km?.section_title || "Audit score",
    period_a_label: km?.period_a_label || "",
    period_b_label: km?.period_b_label || "",
    slide_no: km?.slide_no || 10,
    note: km?.note || "",
    rows: km?.rows || [],
    score_source: km?.score_source || "",
    score_computed_at: km?.score_computed_at || "",
    score_breakdown: km?.score_breakdown || {},
    score_process: km?.score_process,
    score_action: km?.score_action,
    score_total: km?.score_total,
    score_tier: km?.score_tier,
  });

  const updateRow = (index, key, value) => {
    setFields((f) => ({
      ...f,
      rows: (f.rows || []).map((row, i) => (i === index ? { ...row, [key]: value } : row)),
      score_source: "manual",
    }));
  };

  const addRow = () => {
    setFields((f) => ({
      ...f,
      rows: [...(f.rows || []), { particulars: "", period_a: "", period_b: "", emphasis: false }],
      score_source: "manual",
    }));
  };

  const removeRow = (index) => {
    setFields((f) => ({
      ...f,
      rows: (f.rows || []).filter((_, i) => i !== index),
      score_source: "manual",
    }));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/key-metrics", { params: apiParams });
      setFields(hydrateFields(data.key_metrics_fields));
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

  const recalculateScore = async () => {
    const id = reportId || targetReportId;
    if (!id) {
      toast.error(isEditMode ? "Report context missing" : "Choose a report library first, or open Key metrics from an uploaded report");
      return;
    }
    setRecomputing(true);
    try {
      const { data } = await api.post(`/audit-observations/${id}/key-metrics/recompute`);
      if (data.skipped) {
        toast.message(
          data.reason === "no_observations"
            ? "No rated observations — existing scores left unchanged"
            : data.reason === "manual_override"
              ? "Manual override in place (use force via Recalculate)"
              : `Skipped: ${data.reason || "unchanged"}`,
        );
        if (data.key_metrics_fields) setFields(hydrateFields(data.key_metrics_fields));
      } else {
        setFields(hydrateFields(data.key_metrics_fields));
        toast.success(
          `Score recalculated: ${data.score?.total ?? "—"} · ${data.score?.tier || ""}`.trim(),
        );
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Recalculate failed"));
    } finally {
      setRecomputing(false);
    }
  };

  const saveDraft = async () => {
    setSaving(true);
    try {
      await api.post("/audit-observations/manual/key-metrics", savePayload({
        key_metrics_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Key metrics snapshot saved to report" : "Key metrics snapshot saved as draft");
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
      await api.post("/audit-observations/manual/key-metrics", savePayload({
        key_metrics_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Key metrics snapshot added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2.5 py-2 text-sm";
  const areaCls = `${inputCls} resize-y min-h-[3rem]`;
  const counts = scoreBreakdown?.process?.counts_by_rating || {};
  const breakdownTip = [
    counts.High != null ? `High ${counts.High}` : null,
    counts.Medium != null ? `Med ${counts.Medium}` : null,
    counts.Low != null ? `Low ${counts.Low}` : null,
    scoreBreakdown?.process?.process_max != null
      ? `Process max ${scoreBreakdown.process.process_max}`
      : null,
    scoreBreakdown?.action?.action_max != null
      ? `Action max ${scoreBreakdown.action.action_max}`
      : null,
  ].filter(Boolean).join(" · ");

  return (
    <div className="space-y-4" data-testid="new-audit-report-key-metrics">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Key metrics snapshot"
        subtitle="Audit score table — Process / Action taken / Total score and Audit tier rating across periods"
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

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] gap-4">
        <Card className="p-4 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={
                scoreSource === "manual"
                  ? "text-[10px] mono uppercase px-2 py-0.5 border border-amber-300 text-amber-900 bg-amber-50"
                  : scoreSource === "computed"
                    ? "text-[10px] mono uppercase px-2 py-0.5 border border-emerald-300 text-emerald-900 bg-emerald-50"
                    : "text-[10px] mono uppercase px-2 py-0.5 border border-border text-muted-foreground"
              }
              title={breakdownTip || undefined}
            >
              {scoreSource === "manual"
                ? "Manual override"
                : scoreSource === "computed"
                  ? "Computed"
                  : "Score source —"}
            </span>
            {breakdownTip ? (
              <span className="text-[10px] text-muted-foreground" title={breakdownTip}>
                {breakdownTip}
              </span>
            ) : null}
            <SecondaryButton
              type="button"
              className="ml-auto"
              disabled={loading || recomputing || !(reportId || targetReportId)}
              onClick={recalculateScore}
            >
              <RefreshCw size={14} className={recomputing ? "animate-spin" : ""} />
              {recomputing ? "Recalculating…" : "Recalculate score"}
            </SecondaryButton>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <Field label="Section title">
              <input
                className={inputCls}
                disabled={loading}
                value={fields.section_title}
                onChange={(e) => setFields((f) => ({ ...f, section_title: e.target.value }))}
              />
            </Field>
            <Field label="Slide no.">
              <input
                className={inputCls}
                type="number"
                disabled={loading}
                value={fields.slide_no ?? 10}
                onChange={(e) => setFields((f) => ({ ...f, slide_no: Number(e.target.value) || 10 }))}
              />
            </Field>
            <Field label="Period A column">
              <input
                className={inputCls}
                disabled={loading}
                value={fields.period_a_label}
                onChange={(e) => setFields((f) => ({ ...f, period_a_label: e.target.value }))}
                placeholder="2025-26 / Q1 & Q2"
              />
            </Field>
            <Field label="Period B column">
              <input
                className={inputCls}
                disabled={loading}
                value={fields.period_b_label}
                onChange={(e) => setFields((f) => ({ ...f, period_b_label: e.target.value }))}
                placeholder="2025-26 / Q3 & Q4"
              />
            </Field>
          </div>

          <div className="text-[10px] mono uppercase text-muted-foreground">
            Metrics rows (check Bold for Total / Tier emphasis)
          </div>
          <div className="space-y-2 overflow-x-auto">
            <div className="grid grid-cols-[minmax(10rem,1.4fr)_minmax(5rem,0.7fr)_minmax(5rem,0.7fr)_auto_auto] gap-2 text-[10px] mono uppercase text-muted-foreground min-w-[560px]">
              <span>Particulars</span>
              <span>Period A</span>
              <span>Period B</span>
              <span>Bold</span>
              <span />
            </div>
            {(fields.rows || []).map((row, i) => (
              <div
                key={`row-${i}`}
                className="grid grid-cols-[minmax(10rem,1.4fr)_minmax(5rem,0.7fr)_minmax(5rem,0.7fr)_auto_auto] gap-2 items-center min-w-[560px]"
              >
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.particulars || ""}
                  onChange={(e) => updateRow(i, "particulars", e.target.value)}
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.period_a || ""}
                  onChange={(e) => updateRow(i, "period_a", e.target.value)}
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.period_b || ""}
                  onChange={(e) => updateRow(i, "period_b", e.target.value)}
                />
                <label className="flex items-center justify-center gap-1 text-xs">
                  <input
                    type="checkbox"
                    disabled={loading}
                    checked={Boolean(row.emphasis)}
                    onChange={(e) => updateRow(i, "emphasis", e.target.checked)}
                  />
                </label>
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
            <Plus size={12} /> Add row
          </SecondaryButton>

          <Field label="Note">
            <textarea
              className={areaCls}
              rows={2}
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
          <DialogContent className="max-w-[96vw] w-[900px] max-h-[92vh] overflow-y-auto p-0 gap-0">
            <DialogHeader className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <DialogTitle className="text-base">Key metrics snapshot preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style Audit score table with period comparison and tier rating.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <KeyMetricsSlidePreview fields={fields} auditor={auditor} slideNo={fields.slide_no || 10} />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live key metrics slide
          </div>
          <KeyMetricsSlidePreview fields={fields} auditor={auditor} slideNo={fields.slide_no || 10} />
        </div>
      </div>
    </div>
  );
}
