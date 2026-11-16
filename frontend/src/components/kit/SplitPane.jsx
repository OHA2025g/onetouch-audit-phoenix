import React from "react";
import { cn } from "@/lib/utils";

/**
 * Editor + preview grid. Stacks on smaller breakpoints.
 * ratio: "editor-heavy" | "balanced" | "preview-heavy"
 */
const RATIOS = {
  "editor-heavy": "xl:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]",
  balanced: "xl:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]",
  "preview-heavy": "xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]",
};

export function SplitPane({
  editor,
  preview,
  ratio = "balanced",
  className,
  previewSticky = true,
  previewLabel,
}) {
  return (
    <div className={cn("grid grid-cols-1 gap-4", RATIOS[ratio] || RATIOS.balanced, className)}>
      <div className="min-w-0 space-y-4">{editor}</div>
      <div
        className={cn(
          "min-w-0 space-y-3",
          previewSticky && "xl:sticky xl:top-4 xl:self-start",
        )}
      >
        {previewLabel ? (
          <div className="text-eyebrow mono uppercase text-muted-foreground">{previewLabel}</div>
        ) : null}
        {preview}
      </div>
    </div>
  );
}
