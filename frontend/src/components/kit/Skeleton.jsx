import React from "react";
import { cn } from "@/lib/utils";

export function Skeleton({ className }) {
  return (
    <div
      className={cn("animate-pulse rounded-sm bg-secondary/80 border border-border/60", className)}
      aria-hidden
    />
  );
}

export function SkeletonBlock({ lines = 4, className }) {
  return (
    <div className={cn("space-y-3 p-4", className)} aria-busy="true" aria-label="Loading">
      <Skeleton className="h-4 w-1/3" />
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton key={i} className={cn("h-3", i === lines - 1 ? "w-2/3" : "w-full")} />
      ))}
    </div>
  );
}
