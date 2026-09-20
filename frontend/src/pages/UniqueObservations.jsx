import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage, downloadExport } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import { Upload, RefreshCw, Download, CheckCircle2, BarChart3, Presentation } from "lucide-react";
import { cn } from "@/lib/utils";

function ValidationBadge({ status }) {
  const s = (status || "proposed").toLowerCase();
  const cls =
    s === "confirmed"
      ? "border-emerald-300 text-emerald-900 bg-emerald-50"
      : s === "rejected"
        ? "border-red-300 text-red-900 bg-red-50"
        : "border-amber-300 text-amber-900 bg-amber-50";
  return (
    <span className={cn("text-[10px] mono uppercase px-1.5 py-0.5 border", cls)}>
      {s}
    </span>
  );
}

export default function UniqueObservations() {
  const [packs, setPacks] = useState([]);
  const [packId, setPackId] = useState("");
  const [pack, setPack] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [savingId, setSavingId] = useState("");
  const [filter, setFilter] = useState("all");
  const [unitFilter, setUnitFilter] = useState("");
  const [edit, setEdit] = useState(null);
  const fileRef = useRef(null);
  const seededRef = useRef(false);

  const loadDashboard = useCallback(async (id) => {
    const { data } = await api.get("/unique-observations/dashboard", {
      params: id ? { pack_id: id } : {},
    });
    setDashboard(data);
  }, []);

  const loadPack = useCallback(async (id) => {
    if (!id) {
      setPack(null);
      return null;
    }
    const { data } = await api.get(`/unique-observations/packs/${id}`);
    setPack(data);
    setPackId(id);
    return data;
  }, []);

  const refresh = useCallback(async (preferId) => {
    setLoading(true);
    try {
      if (!seededRef.current) {
        seededRef.current = true;
        try {
          await api.post("/unique-observations/ensure-sample");
        } catch {
          /* sample optional */
        }
      }
      const { data } = await api.get("/unique-observations/packs");
      const list = data.items || [];
      setPacks(list);
      const id = preferId || packId || list[0]?.id;
      if (id) {
        await loadPack(id);
        await loadDashboard(id);
      } else {
        await loadDashboard();
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load Unique Observations"));
    } finally {
      setLoading(false);
    }
  }, [loadPack, loadDashboard, packId]);

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const items = useMemo(() => {
    let list = pack?.items || [];
    if (unitFilter) list = list.filter((i) => (i.unit || "") === unitFilter);
    if (filter === "confirmed") list = list.filter((i) => i.validation_status === "confirmed");
    if (filter === "proposed") list = list.filter((i) => (i.validation_status || "proposed") === "proposed");
    if (filter === "cross") {
      const themes = new Set((dashboard?.cross_entity_themes || []).map((t) => t.theme));
      list = list.filter((i) => themes.has(i.unique_theme));
    }
    return list;
  }, [pack, filter, unitFilter, dashboard]);

  const units = useMemo(() => {
    const s = new Set((pack?.items || []).map((i) => i.unit).filter(Boolean));
    return Array.from(s).sort();
  }, [pack]);

  const onUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post("/unique-observations/upload", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(`Imported ${data.items?.length || 0} unique observations`);
      await refresh(data.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const openEdit = (item) => {
    setEdit({
      id: item.id,
      unique_theme: item.unique_theme || "",
      rating: item.rating || "",
      area: item.area || "",
      title: item.title || "",
      observation_text: item.observation_text || "",
      implication: item.implication || "",
      root_cause_theme: item.root_cause_theme || "",
      corrective_action: item.corrective_action || "",
      current_status: item.current_status || "",
      target_closure_date: item.target_closure_date || "",
      owner: item.owner || "",
      validation_status: item.validation_status || "proposed",
      mgmt_focus: Boolean(item.mgmt_focus),
    });
  };

  const saveEdit = async () => {
    if (!pack?.id || !edit?.id) return;
    setSavingId(edit.id);
    try {
      const { data } = await api.patch(`/unique-observations/packs/${pack.id}/items/${edit.id}`, edit);
      setPack(data);
      setEdit(null);
      await loadDashboard(data.id);
      toast.success("Unique observation updated");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Update failed"));
    } finally {
      setSavingId("");
    }
  };

  const validateAll = async () => {
    if (!pack?.id) return;
    try {
      const { data } = await api.post(`/unique-observations/packs/${pack.id}/validate`, {
        validation_status: "confirmed",
      });
      setPack(data.pack);
      toast.success(`Validated ${data.updated} item(s)`);
      await loadDashboard(pack.id);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Validation failed"));
    }
  };

  const totals = dashboard?.totals || {};

  return (
    <div className="space-y-6 fade-up" data-testid="unique-observations">
      <SectionHeader
        eyebrow="Agentic AI Reporting"
        title="Unique Observations"
        subtitle="Group-level thematic consolidation (Sample 7) — mark, validate, and Excel import/export Unique themes across entities and business units."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to="/reporting/unique-analytics">
              <BarChart3 size={14} /> Analytics
            </SecondaryButton>
            <SecondaryButton as={Link} to="/reporting/presentations">
              <Presentation size={14} /> Presentations
            </SecondaryButton>
            <SecondaryButton type="button" onClick={() => refresh(packId)}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
            <SecondaryButton
              type="button"
              onClick={() => downloadExport("/unique-observations/template.xlsx", "unique-observations-template.xlsx")}
            >
              <Download size={14} /> Template
            </SecondaryButton>
            {pack?.id && (
              <SecondaryButton
                type="button"
                onClick={() =>
                  downloadExport(
                    `/unique-observations/packs/${pack.id}/export.xlsx`,
                    `unique-${pack.period || pack.id}.xlsx`,
                  )
                }
              >
                <Download size={14} /> Export
              </SecondaryButton>
            )}
            <PrimaryButton type="button" disabled={uploading} onClick={() => fileRef.current?.click()}>
              <Upload size={14} /> {uploading ? "Uploading…" : "Upload Excel"}
            </PrimaryButton>
            <input
              ref={fileRef}
              type="file"
              accept=".xlsx,.xls"
              className="hidden"
              onChange={(e) => onUpload(e.target.files?.[0])}
            />
          </div>
        }
      />

      {loading ? (
        <Loading />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <KpiTile label="Observations" value={String(totals.observations ?? pack?.item_count ?? 0)} tone="ink" />
            <KpiTile label="Themes" value={String(totals.themes ?? pack?.theme_count ?? 0)} tone="ink" />
            <KpiTile label="Cross-entity" value={String(totals.cross_entity_themes ?? 0)} tone="ink" />
            <KpiTile label="Entities" value={String(totals.entities ?? 0)} tone="ink" />
            <KpiTile label="Business units" value={String(totals.units ?? 0)} tone="ink" />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label className="text-[10px] mono uppercase text-muted-foreground">Pack</label>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm min-w-[16rem]"
              value={packId}
              onChange={async (e) => {
                const id = e.target.value;
                setPackId(id);
                await loadPack(id);
                await loadDashboard(id);
              }}
            >
              {packs.map((p) => (
                <option key={p.id} value={p.id}>
                  {(p.period || "Pack") + ` · ${p.item_count || 0} obs · ${p.theme_count || 0} themes`}
                </option>
              ))}
            </select>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm"
              value={unitFilter}
              onChange={(e) => setUnitFilter(e.target.value)}
            >
              <option value="">All units</option>
              {units.map((u) => (
                <option key={u} value={u}>{u}</option>
              ))}
            </select>
            <div className="flex flex-wrap gap-1 ml-auto">
              {[
                { id: "all", label: "All" },
                { id: "proposed", label: "Proposed" },
                { id: "confirmed", label: "Confirmed" },
                { id: "cross", label: "Cross-entity" },
              ].map((f) => (
                <button
                  key={f.id}
                  type="button"
                  className={cn(
                    "text-[10px] mono uppercase px-2 py-1 border",
                    filter === f.id ? "border-ink bg-secondary" : "border-border text-muted-foreground",
                  )}
                  onClick={() => setFilter(f.id)}
                >
                  {f.label}
                </button>
              ))}
            </div>
            <SecondaryButton type="button" onClick={validateAll}>
              <CheckCircle2 size={14} /> Confirm all
            </SecondaryButton>
          </div>

          <Card className="p-0 overflow-hidden">
            <CardHeader
              eyebrow={pack?.period || "Unique"}
              title={pack?.title || "Consolidated unique observations"}
              right={<span className="text-[10px] mono">{items.length} shown</span>}
            />
            <div className="overflow-x-auto">
              <table className="w-full text-sm min-w-[980px]">
                <thead>
                  <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border bg-secondary/30">
                    <th className="text-left py-2 px-3 font-medium">#</th>
                    <th className="text-left py-2 px-2 font-medium">Unique theme</th>
                    <th className="text-left py-2 px-2 font-medium">Entity</th>
                    <th className="text-left py-2 px-2 font-medium">Unit</th>
                    <th className="text-left py-2 px-2 font-medium">Area</th>
                    <th className="text-left py-2 px-2 font-medium">Rating</th>
                    <th className="text-left py-2 px-2 font-medium">Title</th>
                    <th className="text-left py-2 px-2 font-medium">Status</th>
                    <th className="text-left py-2 px-3 font-medium" />
                  </tr>
                </thead>
                <tbody>
                  {items.map((it) => (
                    <tr key={it.id} className="border-b border-border/70 hover:bg-secondary/20 align-top">
                      <td className="py-2 px-3 mono text-xs">{it.sr_no}</td>
                      <td className="py-2 px-2 text-xs font-medium max-w-[10rem]">{it.unique_theme}</td>
                      <td className="py-2 px-2 text-xs max-w-[9rem]">{it.entity}</td>
                      <td className="py-2 px-2 text-xs">{it.unit}</td>
                      <td className="py-2 px-2 text-xs max-w-[8rem]">{it.area}</td>
                      <td className="py-2 px-2 text-xs">{it.rating}</td>
                      <td className="py-2 px-2 text-xs max-w-md">
                        <div className="line-clamp-2">{it.title || it.observation_text}</div>
                      </td>
                      <td className="py-2 px-2"><ValidationBadge status={it.validation_status} /></td>
                      <td className="py-2 px-3">
                        <SecondaryButton type="button" onClick={() => openEdit(it)}>Edit</SecondaryButton>
                      </td>
                    </tr>
                  ))}
                  {!items.length && (
                    <tr>
                      <td colSpan={9} className="py-10 text-center text-sm text-muted-foreground">
                        No rows match filters. Upload Sample 7 Excel or change filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {(dashboard?.cross_entity_themes || []).length > 0 && (
            <Card className="p-4 space-y-2">
              <div className="text-[10px] mono uppercase text-muted-foreground">Cross-entity themes</div>
              <div className="flex flex-wrap gap-2">
                {(dashboard.cross_entity_themes || []).map((t) => (
                  <span key={t.theme} className="text-xs border border-border px-2 py-1 bg-secondary/30">
                    {t.theme} · {t.entity_count} entities · {t.observation_count} obs · {t.max_rating}
                  </span>
                ))}
              </div>
            </Card>
          )}
        </>
      )}

      {edit && (
        <div className="fixed inset-0 z-50 bg-black/40 flex items-end md:items-center justify-center p-4">
          <Card className="w-full max-w-2xl max-h-[90vh] overflow-y-auto p-4 space-y-3">
            <div className="text-sm font-medium">Edit unique observation</div>
            {[
              ["unique_theme", "Unique theme"],
              ["rating", "Rating"],
              ["area", "Area"],
              ["title", "Title"],
              ["observation_text", "Observation"],
              ["implication", "Implication"],
              ["root_cause_theme", "Root cause theme"],
              ["corrective_action", "Corrective action"],
              ["current_status", "Current status"],
              ["target_closure_date", "Target closure"],
              ["owner", "Owner"],
            ].map(([key, label]) => (
              <label key={key} className="block text-[10px] mono uppercase text-muted-foreground">
                {label}
                {key === "observation_text" || key === "implication" || key === "corrective_action" ? (
                  <textarea
                    className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm min-h-[4rem]"
                    value={edit[key] || ""}
                    onChange={(e) => setEdit((x) => ({ ...x, [key]: e.target.value }))}
                  />
                ) : (
                  <input
                    className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm"
                    value={edit[key] || ""}
                    onChange={(e) => setEdit((x) => ({ ...x, [key]: e.target.value }))}
                  />
                )}
              </label>
            ))}
            <label className="block text-[10px] mono uppercase text-muted-foreground">
              Validation
              <select
                className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm"
                value={edit.validation_status}
                onChange={(e) => setEdit((x) => ({ ...x, validation_status: e.target.value }))}
              >
                <option value="proposed">Proposed</option>
                <option value="confirmed">Confirmed</option>
                <option value="rejected">Rejected</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={Boolean(edit.mgmt_focus)}
                onChange={(e) => setEdit((x) => ({ ...x, mgmt_focus: e.target.checked }))}
              />
              Management focus area
            </label>
            <div className="flex gap-2 justify-end pt-2 border-t border-border">
              <SecondaryButton type="button" onClick={() => setEdit(null)}>Cancel</SecondaryButton>
              <PrimaryButton type="button" disabled={Boolean(savingId)} onClick={saveEdit}>
                {savingId ? "Saving…" : "Save"}
              </PrimaryButton>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
