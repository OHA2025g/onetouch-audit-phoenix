import React from "react";
import { ChartPanel, chartById } from "./ChartPanel";

export default function WorkflowSlaView({ data, onEntitySelect }) {
  const charts = data.charts || [];
  const funnel = chartById(charts, "sla_funnel");
  const dept = chartById(charts, "dept_load");
  const ladder = chartById(charts, "escalation_ladder");
  const linked = chartById(charts, "linked_exposure");
  const evidence = chartById(charts, "evidence_gap");
  const sev = chartById(charts, "severity_donut");
  const ctrl = chartById(charts, "control_pareto");
  const ctrlExp = chartById(charts, "control_exposure");
  const entity = chartById(charts, "entity_hbar");

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {funnel && <ChartPanel chart={funnel} onEntitySelect={onEntitySelect} />}
        {dept && <ChartPanel chart={dept} onEntitySelect={onEntitySelect} />}
        {ladder && <ChartPanel chart={ladder} onEntitySelect={onEntitySelect} />}
        {linked && <ChartPanel chart={linked} onEntitySelect={onEntitySelect} />}
        {sev && <ChartPanel chart={sev} onEntitySelect={onEntitySelect} />}
        {ctrl && <ChartPanel chart={ctrl} onEntitySelect={onEntitySelect} />}
        {ctrlExp && <ChartPanel chart={ctrlExp} onEntitySelect={onEntitySelect} />}
        {evidence && <ChartPanel chart={evidence} onEntitySelect={onEntitySelect} />}
        {entity && <ChartPanel chart={entity} onEntitySelect={onEntitySelect} />}
      </div>
    </div>
  );
}
