import React from "react";
import { Card, CardHeader } from "@/components/Atoms";
import { fmtINR } from "@/lib/api";
import { ChartPanel, chartById } from "./ChartPanel";

export default function FinancialBridgeView({ data, onEntitySelect }) {
  const charts = data.charts || [];
  const bridge = chartById(charts, "bridge");
  const entity = chartById(charts, "entity_hbar");
  const buckets = chartById(charts, "bucket_waterfall");
  const gap = chartById(charts, "provision_gap_pareto");
  const recon = data.reconciliation;

  return (
    <div className="space-y-6">
      {recon?.lines?.length > 0 && (
        <Card>
          <CardHeader eyebrow="Reconciliation" title={recon.headline || "Bridge"} />
          <div className="p-5 grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            {recon.lines.map((line) => (
              <div key={line.label} className="border border-slate-100 bg-slate-50/50 px-3 py-2">
                <div className="mono text-[10px] uppercase text-slate-500">{line.label}</div>
                <div className={`text-sm tabular-nums font-medium ${line.value < 0 ? "text-amber-700" : "text-slate-900"}`}>
                  {fmtINR(Math.abs(line.value))}
                  {line.signed === "minus" ? " −" : ""}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {bridge && <ChartPanel chart={bridge} onEntitySelect={onEntitySelect} />}
        {entity && <ChartPanel chart={entity} onEntitySelect={onEntitySelect} />}
        {buckets && <ChartPanel chart={buckets} onEntitySelect={onEntitySelect} />}
        {gap && <ChartPanel chart={gap} onEntitySelect={onEntitySelect} />}
      </div>
    </div>
  );
}
