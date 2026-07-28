import React from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { fmtINR } from "@/lib/api";

const TICK = { fontSize: 10, fill: "hsl(var(--muted-foreground))" };
const GRID = "hsl(var(--border))";

export function EntityHBar({ series = [], height = 300, valueIsMoney = true, onBarClick, secondaryKey }) {
  const data = series.map((s) => ({
    ...s,
    label: (s.name || s.key || "").slice(0, 22),
  }));

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }}>
        <CartesianGrid strokeDasharray="2 2" stroke={GRID} horizontal={false} />
        <XAxis
          type="number"
          tick={TICK}
          tickFormatter={(v) => (valueIsMoney && v >= 1000 ? `${(v / 1e7).toFixed(1)}Cr` : v)}
        />
        <YAxis type="category" dataKey="label" width={100} tick={TICK} />
        <Tooltip
          formatter={(v, name) => {
            if (name === "value") return [valueIsMoney && v >= 1000 ? fmtINR(v) : v, "Value"];
            if (secondaryKey && name === secondaryKey) return [v, "Avg SLA %"];
            return [v, name];
          }}
          labelFormatter={(_, p) => p?.[0]?.payload?.name || _}
          contentStyle={{ fontSize: 11 }}
        />
        <Bar
          dataKey="value"
          cursor={onBarClick ? "pointer" : "default"}
          onClick={(d) => onBarClick?.(d)}
        >
          {data.map((d, i) => (
            <Cell key={d.key || i} fill={i < 3 ? "hsl(var(--crit))" : "hsl(var(--chart-1))"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
