import React from "react";

export const Loading = () => (
  <div className="p-12 text-center" data-testid="page-loading">
    <div className="mono text-[11px] uppercase tracking-wider text-slate-500">Loading…</div>
  </div>
);

export const LoadError = ({ message = "Failed to load data", onRetry }) => (
  <div className="p-12 text-center space-y-3" data-testid="page-load-error">
    <div className="mono text-[11px] uppercase tracking-wider text-red-600">{message}</div>
    {onRetry && (
      <button
        type="button"
        onClick={onRetry}
        className="mono text-[11px] uppercase border border-slate-300 px-3 py-2 hover:border-blue-700"
      >
        Retry
      </button>
    )}
  </div>
);
