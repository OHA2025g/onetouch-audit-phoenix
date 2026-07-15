import React, { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from "recharts";
import { fmtINR } from "@/lib/api";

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

  const ageingFill = (i) => (i < 3 ? "#1d4ed8" : i < 5 ? "#f59e0b" : "#dc2626");

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 10, bottom: 36, left: 0 }}>
        <CartesianGrid strokeDasharray="2 2" stroke="#eee" />
        <XAxis
          dataKey="name"
          tick={{ fontSize: 10, fill: "#64748b", fontFamily: "JetBrains Mono" }}
          angle={-28}
          dy={12}
          interval={0}
        />
        <YAxis
          tick={{ fontSize: 10, fill: "#64748b" }}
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
                    ? "#dc2626"
                    : d.step_type === "decrease"
                      ? "#f59e0b"
                      : d.step_type === "result"
                        ? "#059669"
                        : "#1d4ed8"
              }
            />
          ))}
        </Bar>
        <ReferenceLine y={0} stroke="#cbd5e1" />
      </BarChart>
    </ResponsiveContainer>
  );
}
