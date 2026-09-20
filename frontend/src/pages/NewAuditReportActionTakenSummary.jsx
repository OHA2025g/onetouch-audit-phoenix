import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import ActionTakenSummarySlidePreview from "@/components/ActionTakenSummarySlidePreview";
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
  open_prior: "-",
  implemented: "-",
  not_due: "-",
  added_current: "-",
  open_as_on: "-",
  emphasis: false,
};

const EMPTY_ITEM = {
  slide_title: "Action taken summary for previous audit observations (Status as on 30-Mar-26)",
  slide_no: 33,
  status_as_on: "30-Mar-26",
  group_header: "Total Observations",
  open_as_on_header: "Open as on 30-Mar-26\n(A-B-C+D)",
  rows: [{ ...EMPTY_ROW }, { ...EMPTY_ROW, area: "Total", emphasis: true }],
  annexure_note: "Refer Annexure 7A for details",
  implemented_heading: "Points which are implemented",
  implemented_points: [""],
  not_implemented_heading: "Points which are not implemented",
  not_implemented_points: [""],
};

const EMPTY = { items: [] };

function Field({ label, children }) {
  return (
    <label className="block text-[10px] mono uppercase text-muted-foreground">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export default function NewAuditReportActionTakenSummary() {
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
        list.push({
          ...EMPTY_ITEM,
          rows: [{ ...EMPTY_ROW }, { ...EMPTY_ROW, area: "Total", emphasis: true }],
          implemented_points: [""],
          not_implemented_points: [""],
        });
      }
      list[itemIdx] = { ...list[itemIdx], ...patch };
      return { ...f, items: list };
    });
  };

  const updateItem = (key, value) => patchItem({ [key]: value });

  const updateRow = (index, key, value) => {
    const rows = [...(item.rows || [])];
    rows[index] = { ...rows[index], [key]: value };
    if (key === "area") {
      rows[index].emphasis = String(value || "").trim().toLowerCase() === "total";
    }
    patchItem({ rows });
  };

  const updatePoint = (listKey, index, value) => {
    const list = [...(item[listKey] || [])];
    list[index] = value;
    patchItem({ [listKey]: list });
  };

  const addItem = () => {
    const newIdx = (fields.items || []).length;
    setFields((f) => ({
      ...f,
      items: [
        ...(f.items || []),
        {
          ...EMPTY_ITEM,
          slide_no: 33 + (f.items || []).length,
          rows: [{ ...EMPTY_ROW }, { ...EMPTY_ROW, area: "Total", emphasis: true }],
          implemented_points: [""],
          not_implemented_points: [""],
        },
      ],
    }));
    setItemIdx(newIdx);
  };

  const removeItem = () => {
    setFields((f) => {
      const next = (f.items || []).filter((_, i) => i !== itemIdx);
      return {
        ...f,
        items: next.length
          ? next
          : [
              {
                ...EMPTY_ITEM,
                rows: [{ ...EMPTY_ROW }, { ...EMPTY_ROW, area: "Total", emphasis: true }],
                implemented_points: [""],
                not_implemented_points: [""],
              },
            ],
      };
    });
    setItemIdx((idx) => Math.max(0, idx - 1));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/action-taken-summary", { params: apiParams });
      setFields({ items: (data.action_taken_summary_fields?.items?.length ? data.action_taken_summary_fields.items : [{
          ...EMPTY_ITEM,
          rows: [{ ...EMPTY_ROW }, { ...EMPTY_ROW, area: "Total", emphasis: true }],
          implemented_points: [""],
          not_implemented_points: [""],
        }]) });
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
      await api.post("/audit-observations/manual/action-taken-summary", savePayload({
        action_taken_summary_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Action taken summary saved to report" : "Action taken summary saved as draft");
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
      await api.post("/audit-observations/manual/action-taken-summary", savePayload({
        action_taken_summary_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Action taken summary added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2 py-1.5 text-xs";
  const areaCls = `${inputCls} resize-y min-h-[2.75rem]`;

  const syncOpenHeader = (statusAsOn) => {
    patchItem({
      status_as_on: statusAsOn,
      open_as_on_header: `Open as on ${statusAsOn || "30-Mar-26"}\n(A-B-C+D)`,
    });
  };

  return (
    <div className="space-y-4" data-testid="new-audit-report-action-taken-summary">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Action taken summary"
        subtitle="Previous audit observations status — area totals, implemented and not-implemented points"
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
                Page {i + 1}
                {it.slide_no ? ` · Slide ${it.slide_no}` : ""}
              </SecondaryButton>
            ))}
            <SecondaryButton type="button" disabled={loading} onClick={addItem}>
              <Plus size={12} /> Add page
            </SecondaryButton>
            <SecondaryButton type="button" disabled={loading || items.length <= 1} onClick={removeItem}>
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
                value={item.slide_no ?? 33}
                onChange={(e) => updateItem("slide_no", Number(e.target.value) || 33)}
              />
            </Field>
            <Field label="Status as on">
              <input
                className={inputCls}
                disabled={loading}
                value={item.status_as_on || ""}
                onChange={(e) => syncOpenHeader(e.target.value)}
              />
            </Field>
            <Field label="Group header">
              <input
                className={inputCls}
                disabled={loading}
                value={item.group_header || ""}
                onChange={(e) => updateItem("group_header", e.target.value)}
              />
            </Field>
          </div>

          <div className="space-y-2 overflow-x-auto">
            <div className="text-[10px] mono uppercase text-muted-foreground">Area summary rows</div>
            <div className="grid grid-cols-[minmax(8rem,1.4fr)_repeat(5,3.5rem)_auto] gap-1.5 text-[9px] mono uppercase text-muted-foreground min-w-[720px]">
              <span>Area</span>
              <span>A</span>
              <span>B</span>
              <span>C</span>
              <span>D</span>
              <span>Open</span>
              <span />
            </div>
            {(item.rows || []).map((row, ri) => (
              <div
                key={`row-${ri}`}
                className="grid grid-cols-[minmax(8rem,1.4fr)_repeat(5,3.5rem)_auto] gap-1.5 items-start min-w-[720px]"
              >
                <input
                  className={inputCls}
                  disabled={loading}
                  value={row.area || ""}
                  onChange={(e) => updateRow(ri, "area", e.target.value)}
                />
                <input className={inputCls} disabled={loading} value={row.open_prior || ""} onChange={(e) => updateRow(ri, "open_prior", e.target.value)} />
                <input className={inputCls} disabled={loading} value={row.implemented || ""} onChange={(e) => updateRow(ri, "implemented", e.target.value)} />
                <input className={inputCls} disabled={loading} value={row.not_due || ""} onChange={(e) => updateRow(ri, "not_due", e.target.value)} />
                <input className={inputCls} disabled={loading} value={row.added_current || ""} onChange={(e) => updateRow(ri, "added_current", e.target.value)} />
                <input className={inputCls} disabled={loading} value={row.open_as_on || ""} onChange={(e) => updateRow(ri, "open_as_on", e.target.value)} />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.rows || []).length <= 1}
                  onClick={() => patchItem({ rows: (item.rows || []).filter((_, j) => j !== ri) })}
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() => patchItem({ rows: [...(item.rows || []), { ...EMPTY_ROW }] })}
            >
              <Plus size={12} /> Add area row
            </SecondaryButton>
          </div>

          <Field label="Annexure note">
            <input
              className={inputCls}
              disabled={loading}
              value={item.annexure_note || ""}
              onChange={(e) => updateItem("annexure_note", e.target.value)}
            />
          </Field>

          <div className="space-y-2">
            <Field label="Implemented heading">
              <input
                className={inputCls}
                disabled={loading}
                value={item.implemented_heading || ""}
                onChange={(e) => updateItem("implemented_heading", e.target.value)}
              />
            </Field>
            {(item.implemented_points || []).map((point, i) => (
              <div key={`imp-${i}`} className="flex gap-2 items-start">
                <textarea
                  className={areaCls}
                  rows={2}
                  disabled={loading}
                  value={point}
                  onChange={(e) => updatePoint("implemented_points", i, e.target.value)}
                />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.implemented_points || []).length <= 1}
                  onClick={() =>
                    patchItem({
                      implemented_points: (item.implemented_points || []).filter((_, j) => j !== i),
                    })
                  }
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() =>
                patchItem({ implemented_points: [...(item.implemented_points || []), ""] })
              }
            >
              <Plus size={12} /> Add implemented point
            </SecondaryButton>
          </div>

          <div className="space-y-2">
            <Field label="Not implemented heading">
              <input
                className={inputCls}
                disabled={loading}
                value={item.not_implemented_heading || ""}
                onChange={(e) => updateItem("not_implemented_heading", e.target.value)}
              />
            </Field>
            {(item.not_implemented_points || []).map((point, i) => (
              <div key={`nimp-${i}`} className="flex gap-2 items-start">
                <textarea
                  className={areaCls}
                  rows={2}
                  disabled={loading}
                  value={point}
                  onChange={(e) => updatePoint("not_implemented_points", i, e.target.value)}
                />
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.not_implemented_points || []).length <= 1}
                  onClick={() =>
                    patchItem({
                      not_implemented_points: (item.not_implemented_points || []).filter((_, j) => j !== i),
                    })
                  }
                >
                  <Minus size={12} />
                </SecondaryButton>
              </div>
            ))}
            <SecondaryButton
              type="button"
              disabled={loading}
              onClick={() =>
                patchItem({ not_implemented_points: [...(item.not_implemented_points || []), ""] })
              }
            >
              <Plus size={12} /> Add not-implemented point
            </SecondaryButton>
          </div>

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
              <DialogTitle className="text-base">Action taken summary preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 status table with implemented and not-implemented observation lists.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20 space-y-6">
              {(fields.items || []).map((it, i) => (
                <ActionTakenSummarySlidePreview
                  key={`dlg-${i}`}
                  item={it}
                  auditor={auditor}
                  slideNo={it.slide_no || 33 + i}
                />
              ))}
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live action taken summary slide
          </div>
          <ActionTakenSummarySlidePreview item={item} auditor={auditor} slideNo={item.slide_no || 33} />
        </div>
      </div>
    </div>
  );
}
