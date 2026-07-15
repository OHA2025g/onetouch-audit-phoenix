// Shared UI atoms specific to OneTouch Audit
import React from "react";
import { Info } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "../lib/utils";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export const Eyebrow = ({ children, className }) => (
  <span className={cn("eyebrow", className)}>{children}</span>
);

const STRIPS = {
  crit: "hsl(0 72% 51%)",
  warn: "hsl(36 96% 50%)",
  good: "hsl(158 64% 40%)",
  info: "hsl(218 80% 56%)",
  ink: "hsl(220 13% 13%)",
};

const InfoRow = ({ label, value }) => (
  <div className="space-y-0.5">
    <div className="mono text-[9px] uppercase tracking-wider text-slate-500">{label}</div>
    <div className="text-xs text-slate-800 leading-relaxed">{value}</div>
  </div>
);

export const KpiTile = ({ label, value, tone = "info", sub, children, testid, info, to }) => (
  <div
    data-testid={testid}
    className={cn(
      "kpi-strip bg-white border border-slate-200 px-5 pt-5 pb-4 flex flex-col gap-2 min-h-[120px] relative group",
      to && "hover:border-slate-400 hover:shadow-sm transition-colors",
    )}
    style={{ "--strip-color": STRIPS[tone] || STRIPS.info }}
  >
    <div className="flex items-start justify-between gap-2 relative z-10">
      <div className="eyebrow">{label}</div>
      {info && (
        <Popover>
          <PopoverTrigger asChild>
            <button
              type="button"
              aria-label={`How ${label} is calculated`}
              data-testid={testid ? `${testid}-info` : undefined}
              className="shrink-0 w-5 h-5 rounded-full border border-slate-300 text-slate-500 hover:border-slate-700 hover:text-slate-900 inline-flex items-center justify-center bg-white"
              onClick={(e) => e.stopPropagation()}
            >
              <Info size={11} strokeWidth={2.25} />
            </button>
          </PopoverTrigger>
          <PopoverContent align="end" side="bottom" className="w-80 p-4 space-y-3 bg-white border border-slate-200 shadow-lg">
            <div className="font-medium text-sm text-slate-900">{label}</div>
            {info.source && <InfoRow label="Excel / Source" value={info.source} />}
            {info.fields && <InfoRow label="Fields used" value={info.fields} />}
            {info.formula && <InfoRow label="Calculation" value={info.formula} />}
            {info.meaning && <InfoRow label="Meaning" value={info.meaning} />}
            {to && (
              <div className="pt-2 border-t border-slate-100">
                <Link to={to} className="mono text-[10px] uppercase text-blue-700 hover:underline">
                  Open deep dive →
                </Link>
              </div>
            )}
          </PopoverContent>
        </Popover>
      )}
    </div>
    {to ? (
      <Link
        to={to}
        className="flex flex-col gap-2 flex-1 outline-none focus-visible:ring-2 focus-visible:ring-blue-600 focus-visible:ring-offset-2"
        data-testid={testid ? `${testid}-link` : undefined}
      >
        <div
          className={cn(
            "text-3xl font-medium tabular-nums tracking-tight",
            tone === "crit" && "text-red-600",
            tone === "warn" && "text-amber-600",
            tone === "good" && "text-emerald-600",
            tone === "info" && "text-slate-900",
            tone === "ink" && "text-slate-900",
          )}
        >
          {value}
        </div>
        {sub && <div className="text-xs text-slate-500 mono">{sub}</div>}
        <div className="mono text-[9px] uppercase text-slate-400 opacity-0 group-hover:opacity-100 transition-opacity mt-auto">
          View drill-down →
        </div>
      </Link>
    ) : (
      <>
        <div
          className={cn(
            "text-3xl font-medium tabular-nums tracking-tight",
            tone === "crit" && "text-red-600",
            tone === "warn" && "text-amber-600",
            tone === "good" && "text-emerald-600",
            tone === "info" && "text-slate-900",
            tone === "ink" && "text-slate-900",
          )}
        >
          {value}
        </div>
        {sub && <div className="text-xs text-slate-500 mono">{sub}</div>}
      </>
    )}
    {children}
  </div>
);

export const RiskBadge = ({ band }) => {
  const map = {
    Low: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Moderate: "bg-amber-50 text-amber-700 border-amber-200",
    High: "bg-orange-50 text-orange-700 border-orange-200",
    "Very High": "bg-red-50 text-red-700 border-red-200",
    Critical: "bg-red-100 text-red-800 border-red-300",
  };
  return (
    <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase tracking-wider border", map[band] || map.High)}>
      {band}
    </span>
  );
};

export const SeverityBadge = ({ sev }) => {
  const map = {
    Critical: "bg-red-100 text-red-800",
    High: "bg-orange-100 text-orange-700",
    Medium: "bg-amber-50 text-amber-700",
    Low: "bg-slate-100 text-slate-600",
  };
  return (
    <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase", map[sev] || map.Medium)}>
      {sev}
    </span>
  );
};

export const StatusPill = ({ status }) => {
  const m = {
    Open: "bg-blue-50 text-blue-700 border-blue-200",
    "In Progress": "bg-indigo-50 text-indigo-700 border-indigo-200",
    "In Review": "bg-violet-50 text-violet-700 border-violet-200",
    Closed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Reopened: "bg-amber-50 text-amber-700 border-amber-200",
    Escalated: "bg-red-50 text-red-700 border-red-200",
  };
  return <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase border", m[status] || m.Open)}>{status}</span>;
};

export const SLAIndicator = ({ pct, escalation }) => {
  const tone = pct >= 100 ? "crit" : pct >= 75 ? "warn" : pct >= 50 ? "info" : "good";
  const colors = { crit: "bg-red-500", warn: "bg-amber-500", info: "bg-blue-500", good: "bg-emerald-500" };
  return (
    <div className="flex items-center gap-2 min-w-[120px]">
      <div className="flex-1 bg-slate-100 h-1.5 relative overflow-hidden">
        <div className={cn("absolute inset-y-0 left-0", colors[tone])} style={{ width: `${Math.min(pct, 150) / 1.5}%` }} />
        <div className="absolute inset-y-0" style={{ left: "66.67%", width: "1px", background: "rgba(0,0,0,0.15)" }} />
      </div>
      <span className="mono text-[10px] tabular-nums text-slate-600 w-10 text-right">{pct}%</span>
      {escalation && <span className="mono text-[9px] px-1 bg-slate-100 text-slate-700 uppercase">{escalation}</span>}
    </div>
  );
};

export const SectionHeader = ({ eyebrow, title, right, action }) => (
  <div className="flex items-end justify-between border-b border-slate-200 pb-3 mb-5">
    <div>
      {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
      <h2 className="text-2xl font-medium tracking-tight">{title}</h2>
    </div>
    <div className="flex items-center gap-3">{right}{action}</div>
  </div>
);

export const Card = ({ children, className, ...rest }) => (
  <div className={cn("bg-white border border-slate-200", className)} {...rest}>{children}</div>
);

export const CardHeader = ({ eyebrow, title, right }) => (
  <div className="px-5 py-3 border-b border-slate-200 flex items-center justify-between">
    <div>
      {eyebrow && <div className="eyebrow mb-0.5">{eyebrow}</div>}
      <div className="font-medium tracking-tight">{title}</div>
    </div>
    <div className="flex items-center gap-2">{right}</div>
  </div>
);

export const EmptyState = ({ title, hint }) => (
  <div className="p-10 text-center text-slate-500">
    <div className="font-medium">{title}</div>
    {hint && <div className="text-xs mt-1 mono">{hint}</div>}
  </div>
);
