import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import DistributionSlidePreview from "@/components/DistributionSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw, Save, CheckCircle2, Plus, Minus } from "lucide-react";

const EMPTY = { rows: [], note: "" };

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportDistribution() {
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
      rows: [...(f.rows || []), { report_type: "", recipient: "", designation: "" }],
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
      const { data } = await api.get("/audit-observations/manual/distribution", { params: apiParams });
      setFields({
        rows: data.distribution_fields?.rows || [],
        note: data.distribution_fields?.note || "",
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
      await api.post("/audit-observations/manual/distribution", savePayload({
        distribution_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Report distribution list saved to report" : "Report distribution list saved as draft");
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
      await api.post("/audit-observations/manual/distribution", savePayload({
        distribution_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Report distribution list added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2.5 py-2 text-sm";
  const areaCls = `${inputCls} resize-y min-h-[3rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-distribution">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Report distribution list"
        subtitle="Draft & Final Report / Final report recipients and designations"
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
          <div className="text-[10px] mono uppercase text-muted-foreground">
            Recipients (leave Report type blank to continue a group)
          </div>
          <div className="space-y-2 overflow-x-auto">
            <div className="grid grid-cols-[minmax(8rem,1fr)_minmax(8rem,1fr)_minmax(10rem,1.4fr)_auto] gap-2 text-[10px] mono uppercase text-muted-foreground min-w-[640px]">
              <span>Report type</span>
              <span>Name of recipient</span>
              <span>Designation</span>
              <span />
            </div>
            {(fields.rows || []).map((row, i) => (
              <div
                key={`row-${i}`}
                className="grid grid-cols-[minmax(8rem,1fr)_minmax(8rem,1fr)_minmax(10rem,1.4fr)_auto] gap-2 items-center min-w-[640px]"
              >
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.report_type || ""}
                  onChange={(e) => updateRow(i, "report_type", e.target.value)}
                  placeholder="Draft & Final Report"
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.recipient || ""}
                  onChange={(e) => updateRow(i, "recipient", e.target.value)}
                  placeholder="Recipient name"
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.designation || ""}
                  onChange={(e) => updateRow(i, "designation", e.target.value)}
                  placeholder="Designation"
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
            <Plus size={12} /> Add recipient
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
          <DialogContent className="max-w-[96vw] w-[1000px] max-h-[92vh] overflow-y-auto p-0 gap-0">
            <DialogHeader className="px-5 pt-5 pb-3 border-b border-border shrink-0">
              <DialogTitle className="text-base">Report distribution list preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style distribution table with Draft & Final / Final report recipients.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <DistributionSlidePreview fields={fields} auditor={auditor} slideNo={5} />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live distribution slide
          </div>
          <DistributionSlidePreview fields={fields} auditor={auditor} slideNo={5} />
        </div>
      </div>
    </div>
  );
}
