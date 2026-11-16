import React from "react";
import { cn } from "@/lib/utils";

const DEFAULT_STEPS = [
  { id: 1, title: "Auditor draft", blurb: "Fill observation details, save draft, send to management" },
  { id: 2, title: "Management response", blurb: "Incident fix, systemic fix, person responsible" },
  { id: 3, title: "Auditor final save", blurb: "Add to report library and download" },
];

/** Sticky multi-step progress rail for workflow editors. */
export function StepRail({ step, steps = DEFAULT_STEPS, className }) {
  return (
    <div
      className={cn(
        "grid grid-cols-1 md:grid-cols-3 gap-2 sticky top-0 z-[5] bg-app/95 backdrop-blur py-2",
        className,
      )}
      data-testid="kit-step-rail"
    >
      {steps.map((s) => {
        const active = step === s.id;
        const done = step > s.id;
        return (
          <div
            key={s.id}
            className={cn(
              "border px-3 py-2",
              active && "border-ink bg-secondary/60",
              done && !active && "border-good/40 bg-good/5",
              !active && !done && "border-border",
            )}
          >
            <div className="text-eyebrow mono uppercase text-muted-foreground">Step {s.id}</div>
            <div className="text-sm font-medium text-ink">{s.title}</div>
            <div className="text-[11px] text-muted-foreground leading-snug">{s.blurb}</div>
          </div>
        );
      })}
    </div>
  );
}
