import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import RiskRatingSlidePreview from "@/components/RiskRatingSlidePreview";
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
  ratings_intro: "",
  ratings: [],
  legends_intro: "",
  legends: [],
  methodology_note: "",
  categories_intro: "",
  categories: [],
};

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportRiskRating() {
  const { isEditMode, withReportId, hubPath, apiParams, savePayload, backToReportPath } = useReportEditContext();
  const [fields, setFields] = useState(EMPTY);
  const [auditor, setAuditor] = useState("N.A. Shah Associates LLP");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [targetReportId, setTargetReportId] = useState("");
  const [reportOptions, setReportOptions] = useState([]);
  const [previewOpen, setPreviewOpen] = useState(false);

  const setText = (key, value) => setFields((f) => ({ ...f, [key]: value }));

  const updateRow = (listKey, index, key, value) => {
    setFields((f) => ({
      ...f,
      [listKey]: (f[listKey] || []).map((row, i) => (i === index ? { ...row, [key]: value } : row)),
    }));
  };

  const addRow = (listKey, blank) => {
    setFields((f) => ({ ...f, [listKey]: [...(f[listKey] || []), blank] }));
  };

  const removeRow = (listKey, index) => {
    setFields((f) => ({
      ...f,
      [listKey]: (f[listKey] || []).filter((_, i) => i !== index),
    }));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/risk-rating", { params: apiParams });
      setFields({
        ratings_intro: data.risk_rating_fields?.ratings_intro || "",
        ratings: data.risk_rating_fields?.ratings || [],
        legends_intro: data.risk_rating_fields?.legends_intro || "",
        legends: data.risk_rating_fields?.legends || [],
        methodology_note: data.risk_rating_fields?.methodology_note || "",
        categories_intro: data.risk_rating_fields?.categories_intro || "",
        categories: data.risk_rating_fields?.categories || [],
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
      await api.post("/audit-observations/manual/risk-rating", savePayload({
        risk_rating_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Risk rating methodology saved to report" : "Risk rating methodology saved as draft");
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
      await api.post("/audit-observations/manual/risk-rating", savePayload({
        risk_rating_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Risk rating methodology added to report library");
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
    <div className="space-y-4" data-testid="new-audit-report-risk-rating">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Risk rating methodology"
        subtitle="Ratings · New/Repeat legends · Categories (People / Process / System)"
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
          <Field label="1. Ratings intro">
            <textarea
              className={areaCls}
              rows={2}
              disabled={loading}
              value={fields.ratings_intro}
              onChange={(e) => setText("ratings_intro", e.target.value)}
            />
          </Field>

          <div className="space-y-2">
            <div className="text-[10px] mono uppercase text-muted-foreground">Ratings table</div>
            {(fields.ratings || []).map((row, i) => (
              <div key={`rt-${i}`} className="grid grid-cols-[1fr_1fr_7rem_auto] gap-2 items-center">
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.rating || ""}
                  onChange={(e) => updateRow("ratings", i, "rating", e.target.value)}
                  placeholder="High risk"
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.indicator || ""}
                  onChange={(e) => updateRow("ratings", i, "indicator", e.target.value)}
                  placeholder="High"
                />
                <select
                  className={inputCls}
                  disabled={loading}
                  value={row.tone || "low"}
                  onChange={(e) => updateRow("ratings", i, "tone", e.target.value)}
                >
                  {["high", "medium", "low", "recommendatory", "informative"].map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </select>
                <SecondaryButton type="button" disabled={loading || fields.ratings.length <= 1} onClick={() => removeRow("ratings", i)}>
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => addRow("ratings", { rating: "", indicator: "", tone: "low" })}
            >
              <Plus size={12} /> Add rating
            </SecondaryButton>
          </div>

          <Field label="2. Legends intro">
            <textarea
              className={areaCls}
              rows={3}
              disabled={loading}
              value={fields.legends_intro}
              onChange={(e) => setText("legends_intro", e.target.value)}
            />
          </Field>

          <div className="space-y-2">
            <div className="text-[10px] mono uppercase text-muted-foreground">Other legends</div>
            {(fields.legends || []).map((row, i) => (
              <div key={`lg-${i}`} className="grid grid-cols-[1fr_1fr_auto] gap-2 items-center">
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.label || ""}
                  onChange={(e) => updateRow("legends", i, "label", e.target.value)}
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.indicator || ""}
                  onChange={(e) => updateRow("legends", i, "indicator", e.target.value)}
                />
                <SecondaryButton type="button" disabled={loading || fields.legends.length <= 1} onClick={() => removeRow("legends", i)}>
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => addRow("legends", { label: "", indicator: "" })}
            >
              <Plus size={12} /> Add legend
            </SecondaryButton>
          </div>

          <Field label="3. Methodology note">
            <textarea
              className={areaCls}
              rows={3}
              disabled={loading}
              value={fields.methodology_note}
              onChange={(e) => setText("methodology_note", e.target.value)}
            />
          </Field>

          <Field label="4. Categories intro">
            <textarea
              className={areaCls}
              rows={2}
              disabled={loading}
              value={fields.categories_intro}
              onChange={(e) => setText("categories_intro", e.target.value)}
            />
          </Field>

          <div className="space-y-2">
            <div className="text-[10px] mono uppercase text-muted-foreground">Categories table</div>
            {(fields.categories || []).map((row, i) => (
              <div key={`cat-${i}`} className="grid grid-cols-[1fr_2fr_auto] gap-2 items-center">
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.category || ""}
                  onChange={(e) => updateRow("categories", i, "category", e.target.value)}
                />
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.description || ""}
                  onChange={(e) => updateRow("categories", i, "description", e.target.value)}
                />
                <SecondaryButton type="button" disabled={loading || fields.categories.length <= 1} onClick={() => removeRow("categories", i)}>
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => addRow("categories", { category: "", description: "" })}
            >
              <Plus size={12} /> Add category
            </SecondaryButton>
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
              <DialogTitle className="text-base">Risk rating methodology preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 style slide with ratings, legends, and category tables.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20">
              <RiskRatingSlidePreview fields={fields} auditor={auditor} slideNo={4} />
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live Risk rating slide
          </div>
          <RiskRatingSlidePreview fields={fields} auditor={auditor} slideNo={4} />
        </div>
      </div>
    </div>
  );
}
