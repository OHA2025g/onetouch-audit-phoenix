// Generic shared table and filter components
import React, { useMemo, useState } from "react";
import { ChevronDown, Download, Search } from "lucide-react";
import { cn } from "../lib/utils";

export function DataTable({
  columns,           // [{key, label, render?(row), align?, sortable?, width?}]
  rows = [],
  searchKeys = [],
  filters = [],      // [{key, label, options:[{value,label}]}]
  initialSort,       // {key, dir:'asc'|'desc'}
  pageSize = 25,
  rowKey = "id",
  emptyMessage = "No items.",
  onRowClick,
  testidPrefix = "tbl",
  exportName = "export.csv",
  toolbarRight,
  density = "comfortable", // "comfortable" | "compact"
}) {
  const cellPad = density === "compact" ? "[&_td]:py-2 [&_th]:py-2" : "";
  const [q, setQ] = useState("");
  const [filterVals, setFilterVals] = useState({});
  const [sort, setSort] = useState(initialSort || null);
  const [page, setPage] = useState(0);

  const filtered = useMemo(() => {
    let r = rows;
    if (q && searchKeys.length) {
      const s = q.toLowerCase();
      r = r.filter(row => searchKeys.some(k => String(row[k] ?? "").toLowerCase().includes(s)));
    }
    for (const f of filters) {
      const v = filterVals[f.key];
      if (v && v !== "all") r = r.filter(row => String(row[f.key]) === String(v));
    }
    if (sort) {
      const dir = sort.dir === "desc" ? -1 : 1;
      r = [...r].sort((a, b) => {
        const av = a[sort.key], bv = b[sort.key];
        if (av === bv) return 0;
        if (av === null || av === undefined) return 1;
        if (bv === null || bv === undefined) return -1;
        if (typeof av === "number" && typeof bv === "number") return (av - bv) * dir;
        return String(av).localeCompare(String(bv)) * dir;
      });
    }
    return r;
  }, [rows, q, filterVals, sort, searchKeys, filters]);

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const pageRows = filtered.slice(page * pageSize, (page + 1) * pageSize);

  const exportCSV = () => {
    const header = columns.map(c => `"${c.label}"`).join(",");
    const lines = filtered.map(row => columns.map(c => {
      let v = row[c.key];
      if (typeof v === "string") v = v.replace(/"/g, '""');
      return `"${v ?? ""}"`;
    }).join(","));
    const blob = new Blob([header + "\n" + lines.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = exportName; a.click();
  };

  return (
    <div data-testid={`${testidPrefix}-wrap`}>
      <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
        <div className="flex items-center gap-2">
          {searchKeys.length > 0 && (
            <div className="relative">
              <Search size={12} className="absolute left-2 top-2.5 text-muted-foreground"/>
              <input
                data-testid={`${testidPrefix}-search`}
                value={q} onChange={e => { setQ(e.target.value); setPage(0); }}
                placeholder="Search…"
                className="text-xs pl-6 pr-3 py-1.5 border border-border bg-card w-56 focus:border-primary outline-none mono"
              />
            </div>
          )}
          {filters.map(f => (
            <select
              key={f.key}
              data-testid={`${testidPrefix}-filter-${f.key}`}
              className="text-xs px-2 py-1.5 border border-border bg-card mono uppercase tracking-wide"
              value={filterVals[f.key] || "all"}
              onChange={e => { setFilterVals(v => ({ ...v, [f.key]: e.target.value })); setPage(0); }}
            >
              <option value="all">{f.label}: ALL</option>
              {f.options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          ))}
          <span className="mono text-[10px] uppercase text-muted-foreground">{filtered.length} rows</span>
        </div>
        <div className="flex items-center gap-2">
          {toolbarRight}
          <button onClick={exportCSV} className="mono text-[10px] uppercase border border-border bg-card px-2 py-1.5 flex items-center gap-1 hover:border-primary/40 hover:bg-secondary/50 transition-colors" data-testid={`${testidPrefix}-export`}>
            <Download size={12}/> Export CSV
          </button>
        </div>
      </div>

      <div className="border border-border overflow-x-auto bg-card shadow-sm">
        <table className={cn("tbl", cellPad)}>
          <thead>
            <tr>
              {columns.map(c => (
                <th key={c.key} style={c.width ? { width: c.width } : undefined} className={cn(c.headerAlign === "left" && "text-left", c.headerAlign === "right" && "text-right")}>
                  {c.sortable ? (
                    <button
                      onClick={() => setSort(s => s && s.key === c.key ? { key: c.key, dir: s.dir === "asc" ? "desc" : "asc" } : { key: c.key, dir: "desc" })}
                      className={cn(
                        "hover:text-foreground flex items-center gap-1 w-full",
                        c.headerAlign === "left" ? "justify-start" : c.headerAlign === "right" ? "justify-end" : "justify-center",
                      )}
                    >
                      {c.label}
                      {sort?.key === c.key && <span className="text-primary">{sort.dir === "asc" ? "↑" : "↓"}</span>}
                    </button>
                  ) : c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {pageRows.length === 0 && (
              <tr><td colSpan={columns.length} className="text-center text-muted-foreground py-8 text-sm">{emptyMessage}</td></tr>
            )}
            {pageRows.map((row, i) => (
              <tr
                key={row[rowKey] || i}
                className={cn(onRowClick && "cursor-pointer")}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                data-testid={`${testidPrefix}-row-${row[rowKey] || i}`}
              >
                {columns.map(c => (
                  <td key={c.key} className={cn(c.align === "right" && "tabular-nums", c.align === "left" && "text-left")}>{c.render ? c.render(row) : row[c.key]}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {pages > 1 && (
        <div className="flex items-center justify-end gap-2 mt-3 mono text-[11px]">
          <button disabled={page === 0} onClick={() => setPage(p => p - 1)} className="px-2 py-1 border border-border bg-card disabled:opacity-40 hover:border-primary/40" data-testid={`${testidPrefix}-prev`}>Prev</button>
          <span className="text-muted-foreground">Page {page + 1} / {pages}</span>
          <button disabled={page + 1 >= pages} onClick={() => setPage(p => p + 1)} className="px-2 py-1 border border-border bg-card disabled:opacity-40 hover:border-primary/40" data-testid={`${testidPrefix}-next`}>Next</button>
        </div>
      )}
    </div>
  );
}
