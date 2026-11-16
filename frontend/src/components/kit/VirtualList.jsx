import React, { useMemo, useRef, useState, useEffect, useCallback } from "react";
import { cn } from "@/lib/utils";

/**
 * Lightweight windowed list for long pickers (observations, parties, etc.).
 * Fixed row height keeps scroll math simple and predictable.
 */
export function VirtualList({
  items = [],
  rowHeight = 56,
  height = 420,
  overscan = 6,
  className,
  renderRow,
  getKey = (item, index) => item?.id ?? index,
  empty = null,
}) {
  const scrollerRef = useRef(null);
  const [scrollTop, setScrollTop] = useState(0);

  const onScroll = useCallback(() => {
    const el = scrollerRef.current;
    if (!el) return;
    setScrollTop(el.scrollTop);
  }, []);

  useEffect(() => {
    const el = scrollerRef.current;
    if (!el) return undefined;
    el.addEventListener("scroll", onScroll, { passive: true });
    return () => el.removeEventListener("scroll", onScroll);
  }, [onScroll]);

  const { start, end, offsetY, totalHeight } = useMemo(() => {
    const total = items.length * rowHeight;
    const startIdx = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan);
    const visible = Math.ceil(height / rowHeight) + overscan * 2;
    const endIdx = Math.min(items.length, startIdx + visible);
    return {
      start: startIdx,
      end: endIdx,
      offsetY: startIdx * rowHeight,
      totalHeight: total,
    };
  }, [items.length, rowHeight, scrollTop, height, overscan]);

  if (!items.length) {
    return empty;
  }

  const slice = items.slice(start, end);

  return (
    <div
      ref={scrollerRef}
      className={cn("overflow-y-auto border border-border bg-card", className)}
      style={{ height }}
      data-testid="virtual-list"
    >
      <div style={{ height: totalHeight, position: "relative" }}>
        <div style={{ transform: `translateY(${offsetY}px)` }}>
          {slice.map((item, i) => {
            const index = start + i;
            return (
              <div key={getKey(item, index)} style={{ height: rowHeight }}>
                {renderRow(item, index)}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
