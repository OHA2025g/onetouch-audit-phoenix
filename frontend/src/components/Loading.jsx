import React from "react";

export const Loading = () => (
  <div className="p-14 text-center fade-up space-y-3" data-testid="page-loading">
    <div className="mx-auto w-8 h-8 border-2 border-border border-t-primary rounded-full animate-spin" />
    <div className="mono text-[11px] uppercase tracking-wider text-muted-foreground">Loading…</div>
  </div>
);

export const LoadError = ({ message = "Failed to load data", onRetry }) => (
  <div className="p-12 text-center space-y-4 fade-up" data-testid="page-load-error">
    <div className="mx-auto max-w-sm border border-border bg-card px-6 py-5 space-y-3">
      <div className="mono text-[11px] uppercase tracking-wider text-crit">{message}</div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 mono text-[11px] uppercase tracking-wide bg-primary text-primary-foreground border border-primary hover:brightness-110"
        >
          Retry
        </button>
      )}
    </div>
  </div>
);
