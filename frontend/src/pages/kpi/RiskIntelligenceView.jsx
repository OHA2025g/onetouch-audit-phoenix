import React from "react";
import { ChartPanel, chartById } from "./ChartPanel";

export default function RiskIntelligenceView({ data, onEntitySelect }) {
  const charts = data.charts || [];
  const donut = chartById(charts, "band_donut");
  const money = chartById(charts, "band_money");
  const heatmap = chartById(charts, "risk_heatmap");
  const factors = chartById(charts, "risk_factor_pareto");
  const entity = chartById(charts, "entity_hbar");

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {donut && <ChartPanel chart={donut} onEntitySelect={onEntitySelect} />}
        {money && <ChartPanel chart={money} onEntitySelect={onEntitySelect} />}
      </div>
      {heatmap && <ChartPanel chart={heatmap} onEntitySelect={onEntitySelect} />}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {factors && <ChartPanel chart={factors} onEntitySelect={onEntitySelect} />}
        {entity && <ChartPanel chart={entity} onEntitySelect={onEntitySelect} />}
      </div>
    </div>
  );
}
