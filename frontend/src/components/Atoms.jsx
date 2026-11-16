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
  crit: "hsl(var(--crit))",
  warn: "hsl(var(--warn))",
  good: "hsl(var(--good))",
  info: "hsl(var(--info))",
  ink: "hsl(var(--ink))",
};

const InfoRow = ({ label, value }) => (
  <div className="space-y-0.5">
    <div className="mono text-[9px] uppercase tracking-wider text-muted-foreground">{label}</div>
    <div className="text-xs text-foreground leading-relaxed">{value}</div>
  </div>
);

export const PrimaryButton = ({ children, className, as: Comp = "button", ...rest }) => (
  <Comp
    className={cn(
      "inline-flex items-center justify-center gap-1.5 px-3.5 py-2 mono text-cta uppercase tracking-wide",
      "bg-primary text-primary-foreground border border-primary",
      "hover:brightness-110 transition-all disabled:opacity-50 disabled:pointer-events-none",
      className,
    )}
    {...rest}
  >
    {children}
  </Comp>
);

export const SecondaryButton = ({ children, className, as: Comp = "button", ...rest }) => (
  <Comp
    className={cn(
      "inline-flex items-center justify-center gap-1.5 px-3.5 py-2 mono text-cta uppercase tracking-wide",
      "bg-card text-foreground border border-border",
      "hover:border-primary/40 hover:bg-secondary/60 transition-colors disabled:opacity-50",
      className,
    )}
    {...rest}
  >
    {children}
  </Comp>
);

export const GhostButton = ({ children, className, as: Comp = "button", ...rest }) => (
  <Comp
    className={cn(
      "inline-flex items-center justify-center gap-1.5 px-3 py-2 mono text-cta uppercase tracking-wide",
      "bg-transparent text-muted-foreground border border-transparent",
      "hover:text-foreground hover:bg-secondary/60 transition-colors disabled:opacity-50",
      className,
    )}
    {...rest}
  >
    {children}
  </Comp>
);

export const DangerButton = ({ children, className, as: Comp = "button", ...rest }) => (
  <Comp
    className={cn(
      "inline-flex items-center justify-center gap-1.5 px-3.5 py-2 mono text-cta uppercase tracking-wide",
      "bg-card text-crit border border-crit/40",
      "hover:bg-crit/5 transition-colors disabled:opacity-50 disabled:pointer-events-none",
      className,
    )}
    {...rest}
  >
    {children}
  </Comp>
);

export const PageHeader = ({ eyebrow, title, subtitle, right, className }) => (
  <div className={cn("flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 mb-6 fade-up", className)}>
    <div className="min-w-0">
      {eyebrow && <div className="eyebrow mb-1.5">{eyebrow}</div>}
      <h1 className="font-serif-display text-3xl sm:text-4xl tracking-tight text-ink leading-none">{title}</h1>
      {subtitle && <p className="mt-2 text-sm text-muted-foreground max-w-2xl leading-relaxed">{subtitle}</p>}
    </div>
    {right && <div className="flex items-center gap-2 shrink-0 flex-wrap">{right}</div>}
  </div>
);

export const KpiTile = ({ label, value, tone = "info", sub, children, testid, info, to }) => (
  <div
    data-testid={testid}
    className={cn(
      "kpi-strip card-lift bg-card border border-border px-5 pt-5 pb-4 flex flex-col gap-2 min-h-[120px] relative group",
      to && "cursor-pointer",
    )}
    style={{ "--strip-color": STRIPS[tone] || STRIPS.info }}
  >
    <div className="flex items-start justify-between gap-2 relative z-10">
      <div className="eyebrow text-muted-foreground">{label}</div>
      {info && (
        <Popover>
          <PopoverTrigger asChild>
            <button
              type="button"
              aria-label={`How ${label} is calculated`}
              data-testid={testid ? `${testid}-info` : undefined}
              className="shrink-0 w-5 h-5 rounded-full border border-border text-muted-foreground hover:border-primary hover:text-primary inline-flex items-center justify-center bg-card"
              onClick={(e) => e.stopPropagation()}
            >
              <Info size={11} strokeWidth={2.25} />
            </button>
          </PopoverTrigger>
          <PopoverContent align="end" side="bottom" className="w-80 p-4 space-y-3 bg-card border border-border shadow-lg">
            <div className="font-medium text-sm text-foreground">{label}</div>
            {info.source && <InfoRow label="Excel / Source" value={info.source} />}
            {info.fields && <InfoRow label="Fields used" value={info.fields} />}
            {info.formula && <InfoRow label="Calculation" value={info.formula} />}
            {info.meaning && <InfoRow label="Meaning" value={info.meaning} />}
            {to && (
              <div className="pt-2 border-t border-border">
                <Link to={to} className="mono text-[10px] uppercase text-primary hover:underline">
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
        className="flex flex-col gap-2 flex-1 outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
        data-testid={testid ? `${testid}-link` : undefined}
      >
        <div
          className={cn(
            "text-3xl font-semibold tabular-nums tracking-tight text-ink",
            tone === "crit" && "text-crit",
            tone === "warn" && "text-warn",
            tone === "good" && "text-good",
          )}
        >
          {value}
        </div>
        {sub && <div className="text-xs text-muted-foreground leading-snug">{sub}</div>}
        <div className="mono text-[9px] uppercase text-primary/70 opacity-0 group-hover:opacity-100 transition-opacity mt-auto">
          View drill-down →
        </div>
      </Link>
    ) : (
      <>
        <div
          className={cn(
            "text-3xl font-semibold tabular-nums tracking-tight text-ink",
            tone === "crit" && "text-crit",
            tone === "warn" && "text-warn",
            tone === "good" && "text-good",
          )}
        >
          {value}
        </div>
        {sub && <div className="text-xs text-muted-foreground leading-snug">{sub}</div>}
      </>
    )}
    {children}
  </div>
);

export const RiskBadge = ({ band }) => {
  const map = {
    Low: "bg-emerald-50 text-emerald-800 border-emerald-200",
    Moderate: "bg-amber-50 text-amber-800 border-amber-200",
    High: "bg-orange-50 text-orange-800 border-orange-200",
    "Very High": "bg-red-50 text-red-800 border-red-200",
    Critical: "bg-red-100 text-red-900 border-red-300",
  };
  return (
    <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase tracking-wider border", map[band] || map.High)}>
      {band}
    </span>
  );
};

export const SeverityBadge = ({ sev }) => {
  const map = {
    Critical: "bg-red-100 text-red-900 border border-red-200",
    High: "bg-orange-100 text-orange-800 border border-orange-200",
    Medium: "bg-amber-50 text-amber-800 border border-amber-200",
    Low: "bg-secondary text-muted-foreground border border-border",
  };
  return (
    <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase", map[sev] || map.Medium)}>
      {sev}
    </span>
  );
};

export const StatusPill = ({ status }) => {
  const m = {
    Open: "bg-sky-50 text-sky-800 border-sky-200",
    "In Progress": "bg-primary/5 text-primary border-primary/20",
    "In Review": "bg-teal-50 text-teal-800 border-teal-200",
    Closed: "bg-emerald-50 text-emerald-800 border-emerald-200",
    Reopened: "bg-amber-50 text-amber-800 border-amber-200",
    Escalated: "bg-red-50 text-red-800 border-red-200",
  };
  return <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase border", m[status] || m.Open)}>{status}</span>;
};

export const SLAIndicator = ({ pct, escalation }) => {
  const tone = pct >= 100 ? "crit" : pct >= 75 ? "warn" : pct >= 50 ? "info" : "good";
  const colors = { crit: "bg-crit", warn: "bg-warn", info: "bg-info", good: "bg-good" };
  return (
    <div className="flex items-center gap-2 min-w-[120px]">
      <div className="flex-1 bg-secondary h-1.5 relative overflow-hidden rounded-sm">
        <div className={cn("absolute inset-y-0 left-0", colors[tone])} style={{ width: `${Math.min(pct, 150) / 1.5}%` }} />
        <div className="absolute inset-y-0" style={{ left: "66.67%", width: "1px", background: "rgba(0,0,0,0.12)" }} />
      </div>
      <span className="mono text-[10px] tabular-nums text-muted-foreground w-10 text-right">{pct}%</span>
      {escalation && <span className="mono text-[9px] px-1 bg-secondary text-foreground uppercase border border-border">{escalation}</span>}
    </div>
  );
};

export const SectionHeader = ({ eyebrow, title, subtitle, right, action }) => (
  <div className="flex items-end justify-between border-b border-border pb-3 mb-5 gap-4">
    <div>
      {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
      <h2 className="text-2xl font-medium tracking-tight text-ink">{title}</h2>
      {subtitle ? <p className="text-sm text-muted-foreground mt-1 max-w-3xl leading-relaxed">{subtitle}</p> : null}
    </div>
    <div className="flex items-center gap-3 shrink-0">{right}{action}</div>
  </div>
);

export const Card = ({ children, className, ...rest }) => (
  <div className={cn("bg-card border border-border card-lift", className)} {...rest}>{children}</div>
);

export const CardHeader = ({ eyebrow, title, right }) => (
  <div className="px-5 py-3.5 border-b border-border flex items-center justify-between bg-secondary/40">
    <div>
      {eyebrow && <div className="eyebrow mb-0.5">{eyebrow}</div>}
      <div className="font-medium tracking-tight text-ink">{title}</div>
    </div>
    <div className="flex items-center gap-2">{right}</div>
  </div>
);

export const EmptyState = ({ title, hint, action, actionLabel, to, className }) => (
  <div className={cn("p-10 text-center space-y-3", className)}>
    <div className="font-medium text-ink">{title}</div>
    {hint && <div className="text-sm text-muted-foreground max-w-md mx-auto leading-relaxed">{hint}</div>}
    {actionLabel && (to || action) && (
      <div className="pt-1">
        {to ? (
          <PrimaryButton as={Link} to={to} data-testid="empty-state-cta">
            {actionLabel}
          </PrimaryButton>
        ) : (
          <PrimaryButton type="button" onClick={action} data-testid="empty-state-cta">
            {actionLabel}
          </PrimaryButton>
        )}
      </div>
    )}
  </div>
);
