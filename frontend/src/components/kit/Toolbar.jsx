import React from "react";
import { cn } from "@/lib/utils";

/** Sticky action row for editors (Save / Preview / Back). */
export function Toolbar({ children, className, sticky = true, busy = false }) {
  return (
    <div
      className={cn(
        "flex flex-wrap items-center gap-2 pt-3 border-t border-border bg-card/95",
        sticky && "xl:sticky xl:bottom-0 xl:z-10 xl:pb-1",
        className,
      )}
      role="toolbar"
      aria-busy={busy || undefined}
    >
      {children}
    </div>
  );
}
