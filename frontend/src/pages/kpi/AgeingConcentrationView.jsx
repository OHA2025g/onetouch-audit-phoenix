import React from "react";
import { ChartPanel, chartById } from "./ChartPanel";

export default function AgeingConcentrationView({ data, onEntitySelect }) {
  const charts = data.charts || [];
  const waterfall = chartById(charts, "bucket_waterfall");
  const stacked = chartById(charts, "stacked_360");
  const entity = chartById(charts, "entity_hbar");

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {waterfall && <div className="lg:col-span-2"><ChartPanel chart={waterfall} onEntitySelect={onEntitySelect} /></div>}
      {stacked && <ChartPanel chart={stacked} onEntitySelect={onEntitySelect} />}
      {entity && <ChartPanel chart={entity} onEntitySelect={onEntitySelect} />}
    </div>
  );
}
