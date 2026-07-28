import React from "react";
import { Card, CardHeader } from "@/components/Atoms";
import {
  WaterfallChart,
  EntityHBar,
  StackedBucketBar,
  RiskHeatmapGrid,
  SlaFunnel,
  DonutSimple,
  ParetoBar,
} from "@/components/charts";

export function ChartPanel({ chart, onEntitySelect }) {
  if (!chart) return null;
  const moneyTypes = ["waterfall", "hbar", "stacked_bar", "pareto"];
  const looksMoney =
    moneyTypes.includes(chart.type) &&
    (chart.series || []).some((s) => (s.value || 0) >= 1000 || (s.b_361_730 || 0) > 0);

  const onBar = (d) => {
    const key = d?.key || d?.entity;
    if (key && onEntitySelect && chart.id?.includes("entity")) onEntitySelect(key);
    else if (key && onEntitySelect && chart.type === "hbar" && d.entity) onEntitySelect(d.entity);
    else if (key && onEntitySelect && chart.id === "entity_hbar") onEntitySelect(key);
  };

  let body = null;
  switch (chart.type) {
    case "waterfall":
      body = (
        <WaterfallChart
          series={chart.series}
          variant={chart.variant === "ageing" || chart.id === "bucket_waterfall" ? "ageing" : "bridge"}
        />
      );
      break;
    case "hbar":
      body = (
        <EntityHBar
          series={chart.series}
          valueIsMoney={looksMoney && !chart.secondary_key}
          secondaryKey={chart.secondary_key}
          onBarClick={(d) => {
            if (chart.id === "entity_hbar" || chart.id?.includes("entity")) {
              onEntitySelect?.(d.key);
            }
          }}
        />
      );
      break;
    case "stacked_bar":
      body = (
        <StackedBucketBar
          series={chart.series}
          keys={chart.keys}
          labels={chart.labels}
          onBarClick={(d) => onEntitySelect?.(d.key)}
        />
      );
      break;
    case "heatmap":
      body = (
        <RiskHeatmapGrid
          series={chart.series}
          bands={chart.bands}
          onCellClick={(entityKey) => onEntitySelect?.(entityKey)}
        />
      );
      break;
    case "funnel":
      body = <SlaFunnel series={chart.series} />;
      break;
    case "donut":
      body = <DonutSimple series={chart.series} />;
      break;
    case "pareto":
      body = <ParetoBar series={chart.series} valueIsMoney={looksMoney} onBarClick={onBar} />;
      break;
    default:
      body = <div className="p-4 text-sm text-muted-foreground">Unsupported chart: {chart.type}</div>;
  }

  return (
    <Card>
      <CardHeader eyebrow="Chart" title={chart.title} />
      <div className="p-3">{body}</div>
    </Card>
  );
}

export function chartById(charts, id) {
  return (charts || []).find((c) => c.id === id);
}
