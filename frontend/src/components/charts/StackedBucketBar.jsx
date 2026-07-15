import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { fmtINR } from "@/lib/api";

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
  const colors = ["#f59e0b", "#dc2626", "#1d4ed8", "#059669"];

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 36, left: 0 }}>
        <CartesianGrid strokeDasharray="2 2" stroke="#eee" />
        <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#64748b" }} angle={-28} dy={12} interval={0} />
        <YAxis tick={{ fontSize: 10, fill: "#64748b" }} tickFormatter={(v) => `${(v / 1e7).toFixed(0)}Cr`} />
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
