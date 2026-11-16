import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

const TONES = {
  info: {
    wrap: "border-info/30 bg-info/5 text-foreground",
    icon: Info,
  },
  error: {
    wrap: "border-crit/40 bg-crit/5 text-foreground",
    icon: AlertCircle,
  },
  success: {
    wrap: "border-good/40 bg-good/5 text-foreground",
    icon: CheckCircle2,
  },
  loading: {
    wrap: "border-border bg-secondary/40 text-muted-foreground",
    icon: Loader2,
  },
};

export function StatusBanner({ tone = "info", title, children, className }) {
  const cfg = TONES[tone] || TONES.info;
  const Icon = cfg.icon;
  return (
    <div
      className={cn(
        "flex items-start gap-2.5 border px-3 py-2.5 text-sm",
        cfg.wrap,
        className,
      )}
      role={tone === "error" ? "alert" : "status"}
    >
      <Icon
        size={14}
        className={cn("mt-0.5 shrink-0", tone === "loading" && "animate-spin")}
        aria-hidden
      />
      <div className="min-w-0 space-y-0.5">
        {title ? <div className="font-medium text-ink text-body-sm">{title}</div> : null}
        {children ? <div className="text-muted-foreground text-body-sm leading-relaxed">{children}</div> : null}
      </div>
    </div>
  );
}
