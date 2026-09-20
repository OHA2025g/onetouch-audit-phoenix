import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage, downloadExport } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { EntityHBar } from "@/components/charts/EntityHBar";
import { toast } from "sonner";
import { Upload, RefreshCw, ArrowLeft, GitCompare, FileDown } from "lucide-react";

export default function AnalyticalDatasets() {
  const [schemas, setSchemas] = useState([]);
  const [datasetType, setDatasetType] = useState("open_exposure");
  const [dashboard, setDashboard] = useState(null);
  const [packs, setPacks] = useState([]);
  const [pack, setPack] = useState(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [packA, setPackA] = useState("");
  const [packB, setPackB] = useState("");
  const [variance, setVariance] = useState(null);
  const fileRef = useRef(null);
  const seededRef = useRef(false);

  const refresh = useCallback(async (preferId, dtype) => {
    const type = dtype || datasetType;
    setLoading(true);
    try {
      if (!seededRef.current && type === "open_exposure") {
        seededRef.current = true;
        try {
          await api.post("/analytical-datasets/ensure-sample");
        } catch { /* optional */ }
      }
      const { data: types } = await api.get("/analytical-datasets/types");
      setSchemas(types.schemas || []);
      const { data: dash } = await api.get("/analytical-datasets/dashboard", {
        params: { dataset_type: type },
      });
      setDashboard(dash);
      const list = dash.packs || [];
      setPacks(list);
      const id = preferId || (pack?.dataset_type === type ? pack?.id : null) || list[0]?.id;
      if (id) {
        const { data } = await api.get(`/analytical-datasets/packs/${id}`);
        setPack(data);
        if (!packA && list[0]) setPackA(list[0].id);
        if (!packB && list[1]) setPackB(list[1].id);
        else if (!packB && list[0]) setPackB(list[0].id);
      } else {
        setPack(null);
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load datasets"));
    } finally {
      setLoading(false);
    }
  }, [datasetType, pack?.id, pack?.dataset_type, packA, packB]);

  useEffect(() => {
    refresh(undefined, datasetType);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [datasetType]);

  const onUpload = async (file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const { data } = await api.post(
        `/analytical-datasets/upload?dataset_type=${encodeURIComponent(datasetType)}`,
        fd,
        { headers: { "Content-Type": "multipart/form-data" } },
      );
      const label = schemas.find((s) => s.dataset_type === datasetType)?.label || datasetType;
      toast.success(`Imported ${label} v${data.version} · ${data.row_count || data.consider_count || 0} rows`);
      await refresh(data.id, datasetType);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const runVariance = async () => {
    if (!packA || !packB) {
      toast.error("Select two packs to compare");
      return;
    }
    try {
      const { data } = await api.get("/analytical-datasets/variance", {
        params: { pack_a: packA, pack_b: packB },
      });
      setVariance(data);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Variance failed"));
    }
  };

  const activeSchema = schemas.find((s) => s.dataset_type === datasetType);
  const isOpenExposure = datasetType === "open_exposure";
  const mallSeries = (pack?.by_mall || []).slice(0, 12).map((r) => ({
    name: r.entity,
    value: r.net_os || 0,
    key: r.entity,
  }));
  const genericRows = pack?.generic_rows
    ? (pack.consider_rows || pack.main_rows || []).slice(0, 40)
    : [];

  return (
    <div className="space-y-6 fade-up" data-testid="analytical-datasets">
      <SectionHeader
        eyebrow="Agentic AI Reporting"
        title="Analytical Datasets"
        subtitle="Upload business-unit datasets for presentation annexes — typed templates, version history, and Open Exposure variance."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to="/reporting/presentations">
              <ArrowLeft size={14} /> Presentations
            </SecondaryButton>
            <SecondaryButton type="button" onClick={() => refresh(pack?.id)}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
            <SecondaryButton
              type="button"
              onClick={() =>
                downloadExport(
                  "/analytical-datasets/template.xlsx",
                  `dataset-template-${datasetType}.xlsx`,
                  { dataset_type: datasetType },
                )
              }
            >
              <FileDown size={14} /> Template
            </SecondaryButton>
            <PrimaryButton type="button" disabled={uploading} onClick={() => fileRef.current?.click()}>
              <Upload size={14} /> {uploading ? "Uploading…" : "Upload"}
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
          <div className="flex flex-wrap gap-2 items-center">
            <label className="text-[10px] mono uppercase text-muted-foreground">Dataset type</label>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm min-w-[16rem]"
              value={datasetType}
              onChange={(e) => {
                setVariance(null);
                setDatasetType(e.target.value);
              }}
            >
              {schemas.map((s) => (
                <option key={s.dataset_type} value={s.dataset_type}>
                  {s.label}
                </option>
              ))}
            </select>
            {activeSchema?.description ? (
              <span className="text-xs text-muted-foreground">{activeSchema.description}</span>
            ) : null}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <KpiTile label="Packs" value={String(dashboard?.pack_count ?? packs.length)} tone="ink" />
            <KpiTile
              label={isOpenExposure ? "Consider rows" : "Rows"}
              value={String(isOpenExposure ? (pack?.consider_count ?? 0) : (pack?.row_count ?? 0))}
              tone="ink"
            />
            <KpiTile label="Party / source rows" value={String(pack?.row_count ?? 0)} tone="ink" />
            <KpiTile label="Version" value={String(pack?.version ?? "—")} tone="ink" />
          </div>

          <div className="flex flex-wrap gap-2 items-center">
            <label className="text-[10px] mono uppercase text-muted-foreground">Pack</label>
            <select
              className="border border-border bg-background px-2 py-1.5 text-sm min-w-[16rem]"
              value={pack?.id || ""}
              onChange={async (e) => {
                if (!e.target.value) {
                  setPack(null);
                  return;
                }
                const { data } = await api.get(`/analytical-datasets/packs/${e.target.value}`);
                setPack(data);
              }}
            >
              {!packs.length && <option value="">No packs</option>}
              {packs.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title || p.dataset_type} · v{p.version} · {p.period || ""} ({p.consider_count || p.row_count || 0})
                </option>
              ))}
            </select>
          </div>

          {isOpenExposure ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <Card className="p-4">
                <CardHeader eyebrow="Open Exposure" title="Net O/s by mall (Consider)" />
                <EntityHBar series={mallSeries} valueIsMoney height={320} />
              </Card>
              <Card className="p-4 space-y-2">
                <CardHeader eyebrow="Top retailers" title="Consider — highest Net O/s" />
                <div className="overflow-x-auto max-h-[20rem]">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                        <th className="text-left py-1">Entity</th>
                        <th className="text-left py-1">Brand</th>
                        <th className="text-right py-1">Net O/s</th>
                        <th className="text-left py-1 pl-2">Remarks</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(pack?.top_retailers || []).slice(0, 20).map((r, i) => (
                        <tr key={i} className="border-b border-border/50 align-top">
                          <td className="py-1 pr-2">{r.entity}</td>
                          <td className="py-1 pr-2">{r.brand}</td>
                          <td className="py-1 text-right mono">{r.net_os ?? "—"}</td>
                          <td className="py-1 pl-2 text-muted-foreground">{r.group_ia_remarks}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            </div>
          ) : (
            <Card className="p-4 space-y-2">
              <CardHeader eyebrow={activeSchema?.label || datasetType} title="Uploaded rows" />
              <div className="overflow-x-auto max-h-[24rem]">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                      {(activeSchema?.headers || Object.keys(genericRows[0] || {})).slice(0, 8).map((h) => (
                        <th key={h} className="text-left py-1 pr-2">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {genericRows.map((r, i) => (
                      <tr key={i} className="border-b border-border/50">
                        {(activeSchema?.headers || Object.keys(r)).slice(0, 8).map((h) => (
                          <td key={h} className="py-1 pr-2">{r[h] ?? "—"}</td>
                        ))}
                      </tr>
                    ))}
                    {!genericRows.length && (
                      <tr>
                        <td colSpan={8} className="py-6 text-center text-muted-foreground">
                          Upload a workbook using the typed template to populate this view.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Card>
          )}

          {isOpenExposure && (
            <Card className="p-4 space-y-3">
              <CardHeader eyebrow="Benchmarking" title="Period variance" />
              <div className="flex flex-wrap gap-2 items-end">
                <label className="text-[10px] mono uppercase text-muted-foreground">
                  Pack A
                  <select
                    className="mt-1 block border border-border bg-background px-2 py-1.5 text-sm"
                    value={packA}
                    onChange={(e) => setPackA(e.target.value)}
                  >
                    {packs.map((p) => (
                      <option key={p.id} value={p.id}>v{p.version} · {p.period || p.id}</option>
                    ))}
                  </select>
                </label>
                <label className="text-[10px] mono uppercase text-muted-foreground">
                  Pack B
                  <select
                    className="mt-1 block border border-border bg-background px-2 py-1.5 text-sm"
                    value={packB}
                    onChange={(e) => setPackB(e.target.value)}
                  >
                    {packs.map((p) => (
                      <option key={p.id} value={p.id}>v{p.version} · {p.period || p.id}</option>
                    ))}
                  </select>
                </label>
                <SecondaryButton type="button" onClick={runVariance}>
                  <GitCompare size={14} /> Compare
                </SecondaryButton>
              </div>
              {variance && (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-[10px] mono uppercase text-muted-foreground border-b border-border">
                        <th className="text-left py-2">Entity</th>
                        <th className="text-right py-2">A Net O/s</th>
                        <th className="text-right py-2">B Net O/s</th>
                        <th className="text-right py-2">Variance</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(variance.by_entity || variance.rows || []).map((r, i) => (
                        <tr key={i} className="border-b border-border/50">
                          <td className="py-2">{r.entity}</td>
                          <td className="text-right mono py-2">{r.net_os_a ?? r.a ?? "—"}</td>
                          <td className="text-right mono py-2">{r.net_os_b ?? r.b ?? "—"}</td>
                          <td className="text-right mono py-2">{r.variance ?? r.delta ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </div>
  );
}
