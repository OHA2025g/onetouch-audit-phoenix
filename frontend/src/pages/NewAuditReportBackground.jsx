import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import BackgroundSlidePreview from "@/components/BackgroundSlidePreview";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw, Save, CheckCircle2 } from "lucide-react";

const EMPTY_FIELDS = {
  scope_of_work: "",
  objectives_of_audit: "",
  management_responsibility: "",
};

function Field({ label, children, required }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      {required ? " *" : ""}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportBackground() {
  const { isEditMode, withReportId, hubPath, apiParams, savePayload, backToReportPath } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY_FIELDS);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const setField = (key, value) => setFields((f) => ({ ...f, [key]: value }));

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data: bg } = await api.get("/audit-observations/manual/background", { params: apiParams });
      setFields({
        scope_of_work: bg.background_fields?.scope_of_work || "",
        objectives_of_audit: bg.background_fields?.objectives_of_audit || "",
        management_responsibility: bg.background_fields?.management_responsibility || "",
      });
      setAuditor(bg.auditor || "N.A. Shah Associates LLP");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not load Background section"));
    }
    try {
      const { data: reports } = await api.get("/audit-observations", { params: { limit: 100 } });
      const opts = (reports.items || []).filter(
        (r) => r.seed_key !== "seed:manual_observations_workspace",
      );
      setReportOptions(opts);
      setTargetReportId((prev) => prev || opts[0]?.id || "");
    } catch {
      /* report library optional for edit mode */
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
      await api.post("/audit-observations/manual/background", savePayload({
        background_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Background saved to report" : "Background section saved as draft");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  const saveToReport = async () => {
    if (!targetReportId) {
      toast.error("Choose a report library to add this Background section to");
      return;
    }
    setSaving(true);
    try {
      await api.post("/audit-observations/manual/background", savePayload({
        background_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Background section added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls =
    "w-full border border-border bg-background px-2.5 py-2 text-sm disabled:opacity-60";
  const areaCls = `${inputCls} resize-y min-h-[6rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-background">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Background Section"
        subtitle="Scope of work · Objectives of audit · Management responsibility"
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
          <Field label="1. Scope of work" required>
            <textarea
              className={areaCls}
              rows={10}
              disabled={loading}
              value={fields.scope_of_work}
              onChange={(e) => setField("scope_of_work", e.target.value)}
              placeholder="Appointment, audit period, areas covered, and scope narrative…"
            />
          </Field>
          <Field label="2. Objectives of audit" required>
            <textarea
              className={areaCls}
              rows={6}
              disabled={loading}
              value={fields.objectives_of_audit}
              onChange={(e) => setField("objectives_of_audit", e.target.value)}
              placeholder="Bullet list of audit objectives…"
            />
          </Field>
          <Field label="3. Management responsibility" required>
            <textarea
              className={areaCls}
              rows={3}
              disabled={loading}
              value={fields.management_responsibility}
              onChange={(e) => setField("management_responsibility", e.target.value)}
              placeholder="Management responsibility statement…"
            />
          </Field>
          <Field label="Auditor">
            <input
              className={inputCls}
              disabled={loading}
              value={auditor}
              onChange={(e) => setAuditor(e.target.value)}
            />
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
              <DialogTitle className="text-base">Background section preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style Background slide — Scope of work, Objectives of audit, Management responsibility.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <BackgroundSlidePreview fields={fields} auditor={auditor} slideNo={3} />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live Background slide
          </div>
          <BackgroundSlidePreview fields={fields} auditor={auditor} slideNo={3} />
        </div>
      </div>
    </div>
  );
}
