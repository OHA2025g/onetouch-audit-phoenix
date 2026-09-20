import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage, downloadExport } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton, KpiTile } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { PresentationSlidePreview } from "@/components/presentation/PresentationSlides";
import { toast } from "sonner";
import { FileDown, RefreshCw, ArrowLeft, CheckSquare } from "lucide-react";
import { cn } from "@/lib/utils";

const PACK_TYPES = [
  { id: "audit_committee", label: "Audit Committee" },
  { id: "management_review", label: "Management Review" },
  { id: "internal_audit", label: "Internal Audit" },
];

export default function PresentationComposer() {
  const [packType, setPackType] = useState("audit_committee");
  const [catalog, setCatalog] = useState([]);
  const [selected, setSelected] = useState([]);
  const [packs, setPacks] = useState([]);
  const [uniquePackId, setUniquePackId] = useState("");
  const [unit, setUnit] = useState("");
  const [run, setRun] = useState(null);
  const [loading, setLoading] = useState(false);
  const [boot, setBoot] = useState(true);

  const loadCatalog = useCallback(async (pt) => {
    const { data } = await api.get("/presentations/catalog", { params: { pack_type: pt } });
    setCatalog(data.slides || []);
    setSelected((data.slides || []).filter((s) => s.selected_by_default).map((s) => s.id));
  }, []);

  useEffect(() => {
    (async () => {
      try {
        try { await api.post("/unique-observations/ensure-sample"); } catch { /* */ }
        try { await api.post("/analytical-datasets/ensure-sample"); } catch { /* */ }
        const { data } = await api.get("/unique-observations/packs");
        setPacks(data.items || []);
        if (data.items?.[0]?.id) setUniquePackId(data.items[0].id);
        await loadCatalog(packType);
      } catch (e) {
        toast.error(apiErrorMessage(e, "Failed to load composer"));
      } finally {
        setBoot(false);
      }
    })();
  }, [loadCatalog, packType]);

  const onPackType = async (pt) => {
    setPackType(pt);
    setRun(null);
    await loadCatalog(pt);
  };

  const toggleSlide = (id) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const compose = async () => {
    setLoading(true);
    try {
      const { data } = await api.post("/presentations/compose", {
        pack_type: packType,
        slide_ids: selected,
        unique_pack_id: uniquePackId || undefined,
        unit: unit || undefined,
      });
      setRun(data);
      toast.success(`Generated ${data.slide_count} slide(s)`);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Compose failed"));
    } finally {
      setLoading(false);
    }
  };

  if (boot) return <Loading />;

  return (
    <div className="space-y-6 fade-up" data-testid="presentation-composer">
      <SectionHeader
        eyebrow="Agentic AI Reporting"
        title="Presentation Composer"
        subtitle="Build Audit Committee, Management Review, or IA decks from Unique Observations, ATR, and analytical annexes."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to="/reporting/unique-observations">
              <ArrowLeft size={14} /> Unique registry
            </SecondaryButton>
            {run?.id && (
              <>
                <PrimaryButton
                  type="button"
                  onClick={() =>
                    downloadExport(`/presentations/runs/${run.id}/export.pdf`, `presentation-${run.id}.pdf`)
                  }
                >
                  <FileDown size={14} /> Export PDF
                </PrimaryButton>
                <SecondaryButton
                  type="button"
                  onClick={() =>
                    downloadExport(`/presentations/runs/${run.id}/export.pptx`, `presentation-${run.id}.pptx`)
                  }
                >
                  <FileDown size={14} /> Export PPTX
                </SecondaryButton>
              </>
            )}
          </div>
        }
      />

      <Card className="p-4 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <label className="text-[10px] mono uppercase text-muted-foreground">
            Pack type
            <select
              className="mt-1 w-full border border-border bg-background px-2 py-2 text-sm"
              value={packType}
              onChange={(e) => onPackType(e.target.value)}
            >
              {PACK_TYPES.map((p) => (
                <option key={p.id} value={p.id}>{p.label}</option>
              ))}
            </select>
          </label>
          <label className="text-[10px] mono uppercase text-muted-foreground">
            Unique pack
            <select
              className="mt-1 w-full border border-border bg-background px-2 py-2 text-sm"
              value={uniquePackId}
              onChange={(e) => setUniquePackId(e.target.value)}
            >
              {packs.map((p) => (
                <option key={p.id} value={p.id}>{p.period || p.id}</option>
              ))}
            </select>
          </label>
          <label className="text-[10px] mono uppercase text-muted-foreground">
            Business unit filter
            <input
              className="mt-1 w-full border border-border bg-background px-2 py-2 text-sm"
              placeholder="e.g. Retail"
              value={unit}
              onChange={(e) => setUnit(e.target.value)}
            />
          </label>
        </div>

        <div>
          <div className="text-[10px] mono uppercase text-muted-foreground mb-2">Slide library</div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {catalog.map((s) => (
              <label
                key={s.id}
                className={cn(
                  "flex items-start gap-2 border px-2 py-2 text-sm cursor-pointer",
                  selected.includes(s.id) ? "border-ink bg-secondary/40" : "border-border",
                )}
              >
                <input
                  type="checkbox"
                  className="mt-1"
                  checked={selected.includes(s.id)}
                  onChange={() => toggleSlide(s.id)}
                />
                <span>
                  <span className="font-medium">{s.title}</span>
                  <span className="block text-[10px] mono text-muted-foreground">{s.id}</span>
                </span>
              </label>
            ))}
          </div>
        </div>

        <PrimaryButton type="button" disabled={loading || !selected.length} onClick={compose}>
          <CheckSquare size={14} /> {loading ? "Generating…" : "Generate presentation"}
        </PrimaryButton>
      </Card>

      {run && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <KpiTile label="Slides" value={String(run.slide_count || 0)} tone="ink" />
            <KpiTile label="Unique obs" value={String(run.unique_totals?.observations ?? "—")} tone="ink" />
            <KpiTile label="Themes" value={String(run.unique_totals?.themes ?? "—")} tone="ink" />
            <KpiTile label="ATR open" value={String(run.atr_totals?.open ?? "—")} tone="ink" />
          </div>
          <div className="space-y-4">
            {(run.slides || []).map((slide) => (
              <PresentationSlidePreview key={slide.id} slide={slide} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
