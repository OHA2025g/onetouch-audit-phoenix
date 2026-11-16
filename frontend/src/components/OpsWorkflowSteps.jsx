import React from "react";
import { Link, useLocation } from "react-router-dom";
import { cn } from "@/lib/utils";

export const OPS_WORKFLOW_STEPS = [
  {
    step: "0",
    label: "Prior years",
    hint: "Upload & maintain historical IA reports",
    to: "/operations/prior-audits",
  },
  {
    step: "1",
    label: "IA Scope Pack",
    hint: "Scope the upcoming audit",
    to: "/operations/ia-scope",
  },
  {
    step: "2",
    label: "Audit observations",
    hint: "Current-period findings",
    to: "/operations/audit-observations",
  },
  {
    step: "3",
    label: "New audit report",
    hint: "Author the live report",
    to: "/operations/new-audit-report",
  },
];

/** Numbered operational workflow. Step 0 sits before the IA Scope Pack. */
export default function OpsWorkflowSteps({ active }) {
  const { pathname } = useLocation();
  const current = active || pathname;
  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-2" data-testid="ops-workflow-steps">
      {OPS_WORKFLOW_STEPS.map((item) => {
        const on = current === item.to || current.startsWith(`${item.to}/`);
        return (
          <Link
            key={item.step}
            to={item.to}
            className={cn(
              "border px-3 py-2 block",
              on ? "border-ink bg-secondary/50" : "border-border hover:bg-secondary/30",
            )}
            data-testid={`ops-step-${item.step}`}
          >
            <div className="text-[10px] mono uppercase text-muted-foreground">Step {item.step}</div>
            <div className="text-sm font-medium">{item.label}</div>
            <div className="text-[11px] text-muted-foreground">{item.hint}</div>
          </Link>
        );
      })}
    </div>
  );
}
