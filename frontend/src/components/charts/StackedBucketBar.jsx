import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { fmtINR } from "@/lib/api";

const TICK = { fontSize: 10, fill: "hsl(var(--muted-foreground))" };
const GRID = "hsl(var(--border))";

export function StackedBucketBar({
  series = [],
  keys = ["b_361_730", "b_above_730"],
  labels = {},
  height = 300,
  onBarClick,
}) {
  const data = series.map((s) => ({
    ...s,
    label: (s.name || s.key || "").slice(0, 14),
  }));
  const colors = [
    "hsl(var(--warn))",
    "hsl(var(--crit))",
    "hsl(var(--chart-1))",
    "hsl(var(--chart-4))",
  ];

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 36, left: 0 }}>
        <CartesianGrid strokeDasharray="2 2" stroke={GRID} />
        <XAxis dataKey="label" tick={TICK} angle={-28} dy={12} interval={0} />
        <YAxis tick={TICK} tickFormatter={(v) => `${(v / 1e7).toFixed(0)}Cr`} />
        <Tooltip
          formatter={(v, name) => [fmtINR(v), labels[name] || name]}
          labelFormatter={(_, p) => p?.[0]?.payload?.name || _}
          contentStyle={{ fontSize: 11 }}
        />
        <Legend formatter={(v) => labels[v] || v} wrapperStyle={{ fontSize: 11 }} />
        {keys.map((k, i) => (
          <Bar
            key={k}
            dataKey={k}
            stackId="a"
            fill={colors[i % colors.length]}
            cursor={onBarClick ? "pointer" : "default"}
            onClick={(d) => onBarClick?.(d)}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
