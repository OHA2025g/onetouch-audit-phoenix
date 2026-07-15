import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { fmtINR } from "@/lib/api";

export function ParetoBar({ series = [], height = 280, valueIsMoney = false, onBarClick }) {
  const data = series.map((s) => ({
    ...s,
    label: (s.name || s.key || "").slice(0, 18),
  }));

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 48, left: 0 }}>
        <CartesianGrid strokeDasharray="2 2" stroke="#eee" />
        <XAxis dataKey="label" tick={{ fontSize: 9, fill: "#64748b" }} angle={-35} dy={14} interval={0} />
        <YAxis
          tick={{ fontSize: 10, fill: "#64748b" }}
          tickFormatter={(v) => (valueIsMoney && v >= 1000 ? `${(v / 1e7).toFixed(1)}Cr` : v)}
        />
        <Tooltip
          formatter={(v) => [valueIsMoney && v >= 1000 ? fmtINR(v) : v, "Value"]}
          labelFormatter={(_, p) => p?.[0]?.payload?.name || _}
          contentStyle={{ fontSize: 11 }}
        />
        <Bar dataKey="value" cursor={onBarClick ? "pointer" : "default"} onClick={(d) => onBarClick?.(d)}>
          {data.map((d, i) => (
            <Cell key={d.key || i} fill={i < 3 ? "#dc2626" : "#475569"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
