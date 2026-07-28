import React from "react";

const COLORS = {
  on_track: "bg-emerald-100 border-emerald-300 text-emerald-800",
  warning: "bg-amber-50 border-amber-300 text-amber-800",
  pre_breach: "bg-orange-50 border-orange-300 text-orange-800",
  breached: "bg-red-50 border-red-300 text-red-800",
  critical: "bg-red-100 border-red-400 text-red-900",
};

export function SlaFunnel({ series = [] }) {
  const max = Math.max(...series.map((s) => s.value || 0), 1);
  return (
    <div className="space-y-2 p-2">
      {series.map((s) => {
        const pct = Math.max(8, ((s.value || 0) / max) * 100);
        const tone = COLORS[s.key] || "bg-secondary/60 border-border text-foreground";
        return (
          <div key={s.key} className="flex items-center gap-3">
            <div className="mono text-[10px] uppercase text-muted-foreground w-28 shrink-0">{s.name}</div>
            <div className="flex-1">
              <div
                className={`border px-3 py-2 mono text-sm font-medium transition-all ${tone} ${s.highlight ? "ring-2 ring-offset-1 ring-primary" : ""}`}
                style={{ width: `${pct}%` }}
              >
                {s.value}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
