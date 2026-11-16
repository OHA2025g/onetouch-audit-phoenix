import React from "react";
import { SkeletonBlock } from "@/components/kit/Skeleton";
import { PrimaryButton } from "@/components/Atoms";

export const Loading = ({ label = "Loading…" }) => (
  <div className="p-6 fade-up space-y-4" data-testid="page-loading" aria-busy="true" aria-label={label}>
    <div className="flex items-center gap-3">
      <div className="w-7 h-7 border-2 border-border border-t-primary rounded-full animate-spin shrink-0" />
      <div className="mono text-cta uppercase tracking-wider text-muted-foreground">{label}</div>
    </div>
    <div className="border border-border bg-card">
      <SkeletonBlock lines={5} />
    </div>
  </div>
);

export const LoadError = ({ message = "Failed to load data", onRetry }) => (
  <div className="p-12 text-center space-y-4 fade-up" data-testid="page-load-error" role="alert">
    <div className="mx-auto max-w-sm border border-border bg-card px-6 py-5 space-y-3">
      <div className="mono text-cta uppercase tracking-wider text-crit">{message}</div>
      {onRetry && (
        <PrimaryButton type="button" onClick={onRetry}>
          Retry
        </PrimaryButton>
      )}
    </div>
  </div>
);
