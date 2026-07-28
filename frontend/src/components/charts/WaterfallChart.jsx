import React, { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from "recharts";
import { fmtINR } from "@/lib/api";

const TICK = { fontSize: 10, fill: "hsl(var(--muted-foreground))", fontFamily: "JetBrains Mono" };
const GRID = "hsl(var(--border))";

/** Ageing bucket bars or bridge waterfall (running total with floating bars). */
export function WaterfallChart({ series = [], variant = "ageing", height = 280, onBarClick }) {
  const data = useMemo(() => {
    if (variant === "ageing") {
      return series.map((s, i) => ({
        ...s,
        display: s.value ?? s.amount ?? 0,
        fillIndex: i,
      }));
    }
    // Bridge: cumulative base + floating segment
    let running = 0;
    return series.map((s) => {
      const signed = s.signed_value ?? s.value ?? 0;
      const isDecrease = s.step_type === "decrease";
      const mag = Math.abs(signed);
      let base = 0;
      let display = mag;
      if (s.step_type === "total" || s.step_type === "subtotal" || s.step_type === "result") {
        base = 0;
        display = mag;
        running = mag;
      } else if (isDecrease) {
        running = Math.max(0, running - mag);
        base = running;
        display = mag;
      } else {
        base = running;
        running += mag;
        display = mag;
      }
      return { ...s, base, display, fillHighlight: !!s.highlight };
    });
  }, [series, variant]);

  const ageingFill = (i) => (i < 3 ? "hsl(var(--chart-1))" : i < 5 ? "hsl(var(--warn))" : "hsl(var(--crit))");

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 10, bottom: 36, left: 0 }}>
        <CartesianGrid strokeDasharray="2 2" stroke={GRID} />
        <XAxis
          dataKey="name"
          tick={TICK}
          angle={-28}
          dy={12}
          interval={0}
        />
        <YAxis
          tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
          tickFormatter={(v) => (v >= 1e6 ? `${(v / 1e7).toFixed(0)}Cr` : v)}
        />
        <Tooltip
          formatter={(v, name) => (name === "base" ? [null, null] : [fmtINR(v), "Amount"])}
          labelFormatter={(l) => l}
          contentStyle={{ fontSize: 11 }}
        />
        {variant !== "ageing" && <Bar dataKey="base" stackId="a" fill="transparent" />}
        <Bar
          dataKey="display"
          stackId={variant === "ageing" ? undefined : "a"}
          cursor={onBarClick ? "pointer" : "default"}
          onClick={(d) => onBarClick?.(d)}
        >
          {data.map((d, i) => (
            <Cell
              key={d.key || i}
              fill={
                variant === "ageing"
                  ? ageingFill(i)
                  : d.fillHighlight
                    ? "hsl(var(--crit))"
                    : d.step_type === "decrease"
                      ? "hsl(var(--warn))"
                      : d.step_type === "result"
                        ? "hsl(var(--good))"
                        : "hsl(var(--chart-1))"
              }
            />
          ))}
        </Bar>
        <ReferenceLine y={0} stroke="hsl(var(--border))" />
      </BarChart>
    </ResponsiveContainer>
  );
}
