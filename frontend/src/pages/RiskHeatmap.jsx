import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { Loading } from "@/pages/Cfo";
import { RiskHeatmapGrid, heatmapDrillPath } from "@/components/charts";

export default function RiskHeatmap() {
  const [d, setD] = useState(null);
  const nav = useNavigate();
  useEffect(() => {
    api.get("/dashboard/cfo").then((r) => setD(r.data));
  }, []);
  if (!d) return <Loading />;

  const series = (d.heatmap || []).map((r) => ({ ...r, key: r.entity }));

  return (
    <div data-testid="risk-heatmap-page" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Risk Intelligence"
        title="Risk Heatmap"
        right={<span className="mono text-[11px] uppercase text-slate-500">Click cell / row / band to investigate</span>}
      />
      <Card className="px-5 py-3 border-dashed">
        <p className="text-sm text-slate-600">
          Counts are parties in each risk band by entity. Click a non-zero cell for that intersection,
          an entity name for all bands at that property, or a band header for enterprise-wide concentration.
        </p>
      </Card>
      <Card>
        <CardHeader eyebrow="Concentration" title="Entity × Risk Band" right={<span className="mono text-[10px] uppercase text-slate-500">Lower = Better</span>} />
        <div className="p-2">
          <RiskHeatmapGrid
            series={series}
            showTotal
            onCellClick={(entity, band) => nav(heatmapDrillPath({ entity, band }))}
            onEntityClick={(entity) => nav(heatmapDrillPath({ entity }))}
            onBandClick={(band) => nav(heatmapDrillPath({ band }))}
          />
        </div>
      </Card>
    </div>
  );
}
