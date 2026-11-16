import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import { api, apiErrorMessage } from "@/lib/api";
import { PrimaryButton, SecondaryButton } from "@/components/Atoms";
import {
  Field,
  TextArea,
  TextInput,
  SelectField,
  SectionEditorLayout,
} from "@/components/kit";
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

export default function NewAuditReportBackground() {
  const { isEditMode, hubPath, apiParams, savePayload } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY_FIELDS);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const setField = (key, value) => setFields((f) => ({ ...f, [key]: value }));

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const { data: bg } = await api.get("/audit-observations/manual/background", { params: apiParams });
      setFields({
        scope_of_work: bg.background_fields?.scope_of_work || "",
        objectives_of_audit: bg.background_fields?.objectives_of_audit || "",
        management_responsibility: bg.background_fields?.management_responsibility || "",
      });
      setAuditor(bg.auditor || "N.A. Shah Associates LLP");
    } catch (e) {
      const msg = apiErrorMessage(e, "Could not load Background section");
      setLoadError(msg);
      toast.error(msg);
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

  return (
    <>
      <SectionEditorLayout
        testId="new-audit-report-background"
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Background Section"
        subtitle="Scope of work · Objectives of audit · Management responsibility"
        loading={loading}
        error={loadError}
        headerRight={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to={hubPath}>
              <ArrowLeft size={14} /> {isEditMode ? "Sections hub" : "New Audit Report"}
            </SecondaryButton>
            <SecondaryButton type="button" onClick={load} disabled={loading}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
          </div>
        }
        previewLabel="Live Background slide"
        preview={<BackgroundSlidePreview fields={fields} auditor={auditor} slideNo={3} />}
        editor={
          <>
            <Field label="1. Scope of work" required>
              <TextArea
                rows={10}
                disabled={loading}
                value={fields.scope_of_work}
                onChange={(e) => setField("scope_of_work", e.target.value)}
                placeholder="Appointment, audit period, areas covered, and scope narrative…"
              />
            </Field>
            <Field label="2. Objectives of audit" required>
              <TextArea
                rows={6}
                disabled={loading}
                value={fields.objectives_of_audit}
                onChange={(e) => setField("objectives_of_audit", e.target.value)}
                placeholder="Bullet list of audit objectives…"
              />
            </Field>
            <Field label="3. Management responsibility" required>
              <TextArea
                rows={3}
                disabled={loading}
                value={fields.management_responsibility}
                onChange={(e) => setField("management_responsibility", e.target.value)}
                placeholder="Management responsibility statement…"
              />
            </Field>
            <Field label="Auditor">
              <TextInput
                disabled={loading}
                value={auditor}
                onChange={(e) => setAuditor(e.target.value)}
              />
            </Field>
            {!isEditMode && (
              <Field label="Add to report library">
                <SelectField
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
                </SelectField>
              </Field>
            )}
          </>
        }
        toolbar={
          <>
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
          </>
        }
      />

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
    </>
  );
}
