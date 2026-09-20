import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import VendorAdvancesSlidePreview from "@/components/VendorAdvancesSlidePreview";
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
  vendor_name: "",
  ageing: "",
  amount: "",
  amount_last: "",
  nature: "",
};

const EMPTY_TABLE = {
  heading: "",
  rows: [{ ...EMPTY_ROW }],
  total_amount: "",
  total_amount_last: "",
};

const EMPTY_ITEM = {
  slide_title: "Unadjusted vendor advances",
  slide_no: 24,
  risk_category: "People & Process",
  risk_rating: "Medium",
  new_repeat: "Repeat",
  amount_unit: "(₹ in lakhs)",
  tables: [{ ...EMPTY_TABLE }],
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

export default function NewAuditReportVendorAdvances() {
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
        list.push({ ...EMPTY_ITEM, tables: [{ ...EMPTY_TABLE, rows: [{ ...EMPTY_ROW }] }] });
      }
      list[itemIdx] = { ...list[itemIdx], ...patch };
      return { ...f, items: list };
    });
  };

  const updateItem = (key, value) => patchItem({ [key]: value });

  const patchTable = (tableIdx, patch) => {
    const tables = [...(item.tables || [])];
    tables[tableIdx] = { ...tables[tableIdx], ...patch };
    patchItem({ tables });
  };

  const updateRow = (tableIdx, rowIdx, key, value) => {
    const tables = [...(item.tables || [])];
    const rows = [...(tables[tableIdx].rows || [])];
    rows[rowIdx] = { ...rows[rowIdx], [key]: value };
    tables[tableIdx] = { ...tables[tableIdx], rows };
    patchItem({ tables });
  };

  const addItem = () => {
    const newIdx = (fields.items || []).length;
    setFields((f) => ({
      ...f,
      items: [...(f.items || []), { ...EMPTY_ITEM, slide_no: 24 + (f.items || []).length, tables: [{ ...EMPTY_TABLE, rows: [{ ...EMPTY_ROW }] }] }],
    }));
    setItemIdx(newIdx);
  };

  const removeItem = () => {
    setFields((f) => {
      const next = (f.items || []).filter((_, i) => i !== itemIdx);
      return { ...f, items: next.length ? next : [{ ...EMPTY_ITEM, tables: [{ ...EMPTY_TABLE, rows: [{ ...EMPTY_ROW }] }] }] };
    });
    setItemIdx((idx) => Math.max(0, idx - 1));
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/audit-observations/manual/vendor-advances", { params: apiParams });
      setFields({ items: (data.vendor_advances_fields?.items?.length ? data.vendor_advances_fields.items : [{ ...EMPTY_ITEM, tables: [{ ...EMPTY_TABLE, rows: [{ ...EMPTY_ROW }] }] }]) });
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
      await api.post("/audit-observations/manual/vendor-advances", savePayload({
        vendor_advances_fields: fields,
        auditor,
      }));
      toast.success(isEditMode ? "Unadjusted vendor advances saved to report" : "Unadjusted vendor advances saved as draft");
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
      await api.post("/audit-observations/manual/vendor-advances", savePayload({
        vendor_advances_fields: fields,
        auditor,
        target_report_id: targetReportId,
      }));
      toast.success("Unadjusted vendor advances added to report library");
      await load();
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not add to report"));
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full border border-border bg-background px-2 py-1.5 text-xs";
  const areaCls = `${inputCls} resize-y min-h-[2.75rem]`;

  return (
    <div className="space-y-4" data-testid="new-audit-report-vendor-advances">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Unadjusted vendor advances"
        subtitle="Vendor advance schedules by category — ageing, amounts, nature — with Medium / People & Process tagging"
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

      <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)] gap-4">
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
              <input className={inputCls} disabled={loading} value={item.slide_title || ""} onChange={(e) => updateItem("slide_title", e.target.value)} />
            </Field>
            <Field label="Slide no.">
              <input className={inputCls} type="number" disabled={loading} value={item.slide_no ?? 24} onChange={(e) => updateItem("slide_no", Number(e.target.value) || 24)} />
            </Field>
            <Field label="Risk category">
              <input className={inputCls} disabled={loading} value={item.risk_category || ""} onChange={(e) => updateItem("risk_category", e.target.value)} />
            </Field>
            <Field label="Risk rating">
              <select className={inputCls} disabled={loading} value={item.risk_rating || "Medium"} onChange={(e) => updateItem("risk_rating", e.target.value)}>
                {RISK_OPTIONS.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </Field>
            <Field label="New / Repeat">
              <select className={inputCls} disabled={loading} value={item.new_repeat || "Repeat"} onChange={(e) => updateItem("new_repeat", e.target.value)}>
                {NR_OPTIONS.map((opt) => <option key={opt} value={opt}>{opt}</option>)}
              </select>
            </Field>
            <Field label="Amount unit">
              <input className={inputCls} disabled={loading} value={item.amount_unit || ""} onChange={(e) => updateItem("amount_unit", e.target.value)} />
            </Field>
          </div>

          {(item.tables || []).map((table, ti) => (
            <div key={`table-${ti}`} className="border border-border p-3 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="text-[10px] mono uppercase text-muted-foreground">Table {ti + 1}</div>
                <SecondaryButton
                  type="button"
                  disabled={loading || (item.tables || []).length <= 1}
                  onClick={() => patchItem({ tables: (item.tables || []).filter((_, j) => j !== ti) })}
                >
                  <Minus size={12} /> Remove table
                </SecondaryButton>
              </div>
              <Field label="Heading">
                <textarea className={areaCls} rows={2} disabled={loading} value={table.heading || ""} onChange={(e) => patchTable(ti, { heading: e.target.value })} />
              </Field>
              <div className="space-y-2 overflow-x-auto">
                <div className="grid grid-cols-[minmax(8rem,1.2fr)_minmax(6rem,0.9fr)_4rem_4rem_minmax(8rem,1.3fr)_auto] gap-1.5 text-[9px] mono uppercase text-muted-foreground min-w-[720px]">
                  <span>Vendor</span>
                  <span>Ageing</span>
                  <span>Amt</span>
                  <span>Last</span>
                  <span>Nature</span>
                  <span />
                </div>
                {(table.rows || []).map((row, ri) => (
                  <div key={`row-${ti}-${ri}`} className="grid grid-cols-[minmax(8rem,1.2fr)_minmax(6rem,0.9fr)_4rem_4rem_minmax(8rem,1.3fr)_auto] gap-1.5 items-start min-w-[720px]">
                    <textarea className={areaCls} rows={2} disabled={loading} value={row.vendor_name || ""} onChange={(e) => updateRow(ti, ri, "vendor_name", e.target.value)} />
                    <input className={inputCls} disabled={loading} value={row.ageing || ""} onChange={(e) => updateRow(ti, ri, "ageing", e.target.value)} />
                    <input className={inputCls} disabled={loading} value={row.amount || ""} onChange={(e) => updateRow(ti, ri, "amount", e.target.value)} />
                    <input className={inputCls} disabled={loading} value={row.amount_last || ""} onChange={(e) => updateRow(ti, ri, "amount_last", e.target.value)} />
                    <textarea className={areaCls} rows={2} disabled={loading} value={row.nature || ""} onChange={(e) => updateRow(ti, ri, "nature", e.target.value)} />
                    <SecondaryButton
                      type="button"
                      disabled={loading || (table.rows || []).length <= 1}
                      onClick={() => {
                        const tables = [...(item.tables || [])];
                        tables[ti] = { ...tables[ti], rows: (tables[ti].rows || []).filter((_, j) => j !== ri) };
                        patchItem({ tables });
                      }}
                    >
                      <Minus size={12} />
                    </SecondaryButton>
                  </div>
                ))}
              </div>
              <div className="flex flex-wrap gap-2">
                <SecondaryButton
                  type="button"
                  disabled={loading}
                  onClick={() => {
                    const tables = [...(item.tables || [])];
                    tables[ti] = { ...tables[ti], rows: [...(tables[ti].rows || []), { ...EMPTY_ROW }] };
                    patchItem({ tables });
                  }}
                >
                  <Plus size={12} /> Add vendor
                </SecondaryButton>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Total amount">
                  <input className={inputCls} disabled={loading} value={table.total_amount || ""} onChange={(e) => patchTable(ti, { total_amount: e.target.value })} placeholder="Auto if blank" />
                </Field>
                <Field label="Total last report">
                  <input className={inputCls} disabled={loading} value={table.total_amount_last || ""} onChange={(e) => patchTable(ti, { total_amount_last: e.target.value })} placeholder="Auto if blank" />
                </Field>
              </div>
            </div>
          ))}

          <SecondaryButton
            type="button"
            disabled={loading}
            onClick={() => patchItem({ tables: [...(item.tables || []), { ...EMPTY_TABLE, rows: [{ ...EMPTY_ROW }] }] })}
          >
            <Plus size={12} /> Add table section
          </SecondaryButton>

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
              <DialogTitle className="text-base">Unadjusted vendor advances preview</DialogTitle>
              <DialogDescription className="text-xs">
                Sample-5 Medium / Repeat slides with accounting-pending and follow-up tables.
              </DialogDescription>
            </DialogHeader>
            <div className="p-4 bg-secondary/20 space-y-6">
              {(fields.items || []).map((it, i) => (
                <VendorAdvancesSlidePreview key={`dlg-${i}`} item={it} auditor={auditor} slideNo={it.slide_no || 24 + i} />
              ))}
            </div>
          </DialogContent>
        </Dialog>

        <div className="space-y-3 xl:sticky xl:top-4">
          <div className="flex items-center gap-2 text-[10px] mono uppercase text-muted-foreground">
            <Eye size={12} /> Live vendor advances slide
          </div>
          <VendorAdvancesSlidePreview item={item} auditor={auditor} slideNo={item.slide_no || 24} />
        </div>
      </div>
    </div>
  );
}
