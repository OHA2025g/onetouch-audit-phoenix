import React, { useEffect, useMemo, useState } from "react";
import { cn } from "@/lib/utils";
import { PrimaryButton, SecondaryButton } from "@/components/Atoms";
import { Pencil, Save, X } from "lucide-react";

const FIELD_DEFS = [
  { id: "background", label: "Background" },
  { id: "observation", label: "Observation" },
  { id: "root_cause", label: "Root Cause" },
  { id: "implication_risk", label: "Implication/Risk" },
  { id: "recommendation", label: "Recommendation" },
];

function RiskBadge({ rating, pointType, category }) {
  if (!rating && !pointType && !category) return null;
  return (
    <div className="flex flex-wrap gap-1.5">
      {category ? (
        <span className="text-[10px] mono uppercase px-1.5 py-0.5 border border-border bg-secondary/50">{category}</span>
      ) : null}
      {pointType ? (
        <span className="text-[10px] mono uppercase px-1.5 py-0.5 border border-border bg-secondary/50">{pointType}</span>
      ) : null}
      {rating ? (
        <span className={cn(
          "text-[10px] mono uppercase px-1.5 py-0.5 border",
          rating === "High" && "border-rose-300 text-rose-800 bg-rose-50",
          rating === "Medium" && "border-amber-300 text-amber-900 bg-amber-50",
          rating === "Low" && "border-sky-300 text-sky-800 bg-sky-50",
          !["High", "Medium", "Low"].includes(rating) && "border-border text-muted-foreground",
        )}>
          {rating}
        </span>
      ) : null}
    </div>
  );
}

function ReportCover({ report, editing, draftMeta, setDraftMeta }) {
  const meta = editing ? draftMeta : report;
  const rows = [
    { label: "Entity", key: "entity" },
    { label: "Location", key: "location" },
    { label: "Period", key: "period" },
    { label: "Report No.", key: "report_no" },
    { label: "Auditor", key: "auditor" },
    { label: "Draft issued", key: "draft_date" },
    { label: "Final issued", key: "final_date" },
  ];

  return (
    <header className="text-center border-b border-border pb-8 mb-8" data-testid="aor-report-cover">
      <p className="text-[10px] mono uppercase tracking-widest text-muted-foreground mb-4">For Internal Discussion Only</p>
      <h1 className="text-2xl md:text-3xl font-semibold tracking-tight text-ink">Internal Audit Report</h1>
      {editing ? (
        <div className="mt-4 max-w-xl mx-auto space-y-2 text-left">
          {rows.map(({ label, key }) => (
            <label key={key} className="block text-[10px] mono uppercase text-muted-foreground">
              {label}
              <input
                value={draftMeta[key] || ""}
                onChange={(e) => setDraftMeta((d) => ({ ...d, [key]: e.target.value }))}
                className="block mt-1 w-full border border-border bg-background px-3 py-2 text-sm text-center"
              />
            </label>
          ))}
        </div>
      ) : (
        <>
          <p className="text-lg font-medium mt-4">{meta.entity || "—"}</p>
          {meta.location ? <p className="text-base text-muted-foreground mt-1">– {meta.location}</p> : null}
          {meta.period ? <p className="text-sm mono mt-3">{meta.period}</p> : null}
          {meta.auditor ? <p className="text-sm mt-4 text-muted-foreground">{meta.auditor}</p> : null}
          <div className="flex flex-wrap justify-center gap-x-6 gap-y-1 mt-6 text-xs text-muted-foreground mono">
            {meta.draft_date ? <span>Draft: {meta.draft_date}</span> : null}
            {meta.final_date ? <span>Final: {meta.final_date}</span> : null}
            {meta.report_no ? <span>Report No. {meta.report_no}</span> : null}
          </div>
        </>
      )}
    </header>
  );
}

function FieldPane({ label, value, editing, onChange, accent }) {
  return (
    <section className="aor-slide-pane">
      <h4 className={cn("aor-slide-pane-label", accent)}>{label}</h4>
      {editing ? (
        <textarea
          rows={Math.min(12, Math.max(3, String(value || "").split("\n").length + 1))}
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
          className="w-full border border-border bg-background px-2 py-1.5 text-sm leading-relaxed resize-y"
        />
      ) : (
        <div className="text-sm leading-relaxed whitespace-pre-wrap text-foreground/90">
          {value || "—"}
        </div>
      )}
    </section>
  );
}

function ObservationBlock({ observation, onSave, saving, defaultEditing = false }) {
  const [editing, setEditing] = useState(defaultEditing);
  const [draft, setDraft] = useState(observation);
  const [note, setNote] = useState("");

  useEffect(() => {
    setDraft(observation);
    setEditing(false);
    setNote("");
  }, [observation]);

  const missing = observation.missing_fields || [];
  const mr = (editing ? draft.management_response : observation.management_response) || {};
  const tables = editing ? (draft.tables || []) : (observation.tables || []);
  const continuations = observation.continuation_pages || [];
  const isSlide = (observation.layout || "slide") === "slide";

  const setField = (id, value) => setDraft((d) => ({ ...d, [id]: value }));
  const setMr = (key, value) => setDraft((d) => ({
    ...d,
    management_response: { ...(d.management_response || {}), [key]: value },
  }));

  const save = async () => {
    const patch = { change_note: note };
    [
      "title", "area", "point_type", "risk_rating", "risk_category", "slide_label",
      ...FIELD_DEFS.map((f) => f.id),
    ].forEach((id) => {
      patch[id] = draft[id] || "";
    });
    patch.management_response = draft.management_response || {};
    patch.tables = draft.tables || [];
    await onSave(observation.id, patch);
    setEditing(false);
    setNote("");
  };

  const cancel = () => {
    setDraft(observation);
    setEditing(false);
    setNote("");
  };

  const mainPage = observation.page_start;
  const mainTables = (tables || []).filter((t) => !mainPage || t.page === mainPage || t.page == null);
  const contOnly = continuations.length
    ? continuations
    : (tables || [])
      .filter((t) => mainPage && t.page && t.page !== mainPage)
      .reduce((acc, t) => {
        const last = acc[acc.length - 1];
        if (last && last.page === t.page) last.tables.push(t);
        else acc.push({ page: t.page, title: observation.title, tables: [t] });
        return acc;
      }, []);

  return (
    <article
      id={`observation-${observation.sr_no}`}
      className="scroll-mt-24 aor-obs-slide border border-border bg-card shadow-sm mb-8"
      data-testid={`aor-report-obs-${observation.sr_no}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 py-4 border-b border-border bg-secondary/20">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <span className="mono text-xs font-medium text-warn">Observation {observation.sr_no}</span>
            {observation.slide_label ? (
              <span className="text-[10px] mono uppercase text-muted-foreground">{observation.slide_label}</span>
            ) : null}
            {observation.page_start ? (
              <span className="text-[10px] mono text-muted-foreground">
                PDF p.{observation.page_start}{observation.page_end && observation.page_end !== observation.page_start ? `–${observation.page_end}` : ""}
              </span>
            ) : null}
            {observation.area ? (
              <span className="text-xs font-medium text-muted-foreground">{observation.area}</span>
            ) : null}
            {!observation.complete ? (
              <span className="text-[10px] mono uppercase text-amber-800 border border-amber-200 px-1.5 py-0.5 bg-amber-50">
                Incomplete ({missing.length})
              </span>
            ) : null}
          </div>
          {editing ? (
            <input
              value={draft.title || ""}
              onChange={(e) => setField("title", e.target.value)}
              className="w-full border border-border bg-background px-2 py-1.5 text-sm font-semibold"
            />
          ) : (
            <h3 className="text-base font-semibold leading-snug text-ink">
              {observation.title || `Observation ${observation.sr_no}`}
            </h3>
          )}
          <div className="mt-2">
            <RiskBadge
              rating={editing ? draft.risk_rating : observation.risk_rating}
              pointType={editing ? draft.point_type : observation.point_type}
              category={editing ? draft.risk_category : observation.risk_category}
            />
          </div>
        </div>
        <div className="flex gap-2">
          {!editing ? (
            <SecondaryButton type="button" onClick={() => setEditing(true)} data-testid={`aor-report-edit-${observation.sr_no}`}>
              <Pencil size={12} /> Edit
            </SecondaryButton>
          ) : (
            <>
              <SecondaryButton type="button" onClick={cancel}>
                <X size={12} /> Cancel
              </SecondaryButton>
              <PrimaryButton type="button" onClick={save} disabled={saving}>
                <Save size={12} /> {saving ? "Saving…" : "Save"}
              </PrimaryButton>
            </>
          )}
        </div>
      </div>

      {editing && (
        <div className="px-5 pt-4 grid grid-cols-1 md:grid-cols-3 gap-3">
          {["area", "risk_category", "point_type", "risk_rating", "slide_label"].map((field) => (
            <label key={field} className="text-[10px] mono uppercase text-muted-foreground">
              {field.replace(/_/g, " ")}
              <input
                value={draft[field] || ""}
                onChange={(e) => setField(field, e.target.value)}
                className="block mt-1 w-full border border-border bg-background px-2 py-1.5 text-xs"
              />
            </label>
          ))}
          <label className="text-[10px] mono uppercase text-muted-foreground md:col-span-3">
            Change note
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Reason for this edit (version history)"
              className="block mt-1 w-full border border-border bg-background px-2 py-1.5 text-xs"
            />
          </label>
        </div>
      )}

      {isSlide ? (
        <div className="aor-slide-grid px-4 py-4">
          <div className="aor-slide-col aor-slide-col-left space-y-4">
            <FieldPane
              label="Background"
              value={editing ? draft.background : observation.background}
              editing={editing}
              onChange={(v) => setField("background", v)}
              accent={missing.includes("background") ? "text-amber-800" : undefined}
            />
            <FieldPane
              label="Observation"
              value={editing ? draft.observation : observation.observation}
              editing={editing}
              onChange={(v) => setField("observation", v)}
              accent={missing.includes("observation") ? "text-amber-800" : undefined}
            />
            {mainTables.map((t, i) => (
              <PdfTable
                key={`main-tbl-${i}`}
                table={t}
                editable={editing}
                onChange={(next) => {
                  const all = [...(draft.tables || [])];
                  const idx = all.findIndex((x) => x === tables[i] || (x.page === t.page && JSON.stringify(x.headers) === JSON.stringify(t.headers)));
                  if (idx >= 0) all[idx] = next;
                  else all[i] = next;
                  setDraft((d) => ({ ...d, tables: all }));
                }}
              />
            ))}
          </div>

          <div className="aor-slide-col aor-slide-col-mid space-y-4">
            <FieldPane
              label="Root Cause"
              value={editing ? draft.root_cause : observation.root_cause}
              editing={editing}
              onChange={(v) => setField("root_cause", v)}
              accent={missing.includes("root_cause") ? "text-amber-800" : undefined}
            />
            <FieldPane
              label="Implication / Risk"
              value={editing ? draft.implication_risk : observation.implication_risk}
              editing={editing}
              onChange={(v) => setField("implication_risk", v)}
              accent={missing.includes("implication_risk") ? "text-amber-800" : undefined}
            />
            <FieldPane
              label="Recommendation"
              value={editing ? draft.recommendation : observation.recommendation}
              editing={editing}
              onChange={(v) => setField("recommendation", v)}
              accent={missing.includes("recommendation") ? "text-amber-800" : undefined}
            />
          </div>

          <div className="aor-slide-col aor-slide-col-right space-y-3">
            <h4 className="aor-slide-pane-label">Management Response</h4>
            <FieldPane
              label="Incident Fix"
              value={mr.incident_fix}
              editing={editing}
              onChange={(v) => setMr("incident_fix", v)}
            />
            <FieldPane
              label="Systemic Fix"
              value={mr.systemic_fix}
              editing={editing}
              onChange={(v) => setMr("systemic_fix", v)}
            />
            <div className="grid grid-cols-1 gap-2 pt-1">
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Person Responsible
                {editing ? (
                  <input
                    value={mr.person_responsible || ""}
                    onChange={(e) => setMr("person_responsible", e.target.value)}
                    className="mt-1 block w-full border border-border px-2 py-1.5 text-sm"
                  />
                ) : (
                  <div className="mt-1 text-sm">{mr.person_responsible || "—"}</div>
                )}
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Owner email
                {editing ? (
                  <input
                    type="email"
                    value={mr.owner_email || ""}
                    onChange={(e) => setMr("owner_email", e.target.value)}
                    className="mt-1 block w-full border border-border px-2 py-1.5 text-sm"
                  />
                ) : (
                  <div className="mt-1 text-sm">{mr.owner_email || "—"}</div>
                )}
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Target date
                {editing ? (
                  <input
                    type="date"
                    value={(() => {
                      const s = String(mr.target_date || "").trim();
                      if (/^\d{4}-\d{2}-\d{2}$/.test(s)) return s;
                      const m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/);
                      if (!m) return "";
                      let y = Number(m[3]);
                      if (y < 100) y += 2000;
                      return `${y}-${String(m[2]).padStart(2, "0")}-${String(m[1]).padStart(2, "0")}`;
                    })()}
                    onChange={(e) => setMr("target_date", e.target.value)}
                    className="mt-1 block w-full border border-border px-2 py-1.5 text-sm"
                  />
                ) : (
                  <div className="mt-1 text-sm flex items-center gap-2">
                    <span>{mr.target_date || "—"}</span>
                    {observation.action_plan_status !== "closed" && (() => {
                      const s = String(mr.target_date || "").trim();
                      let due = null;
                      if (/^\d{4}-\d{2}-\d{2}$/.test(s)) due = new Date(s + "T00:00:00");
                      else {
                        const m = s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$/);
                        if (m) {
                          let y = Number(m[3]);
                          if (y < 100) y += 2000;
                          due = new Date(y, Number(m[2]) - 1, Number(m[1]));
                        }
                      }
                      if (due && due < new Date(new Date().toDateString())) {
                        return (
                          <span className="text-[10px] mono uppercase px-1.5 py-0.5 border border-red-300 text-red-800 bg-red-50">
                            Overdue
                          </span>
                        );
                      }
                      return null;
                    })()}
                  </div>
                )}
              </label>
              <div className="text-[10px] mono uppercase text-muted-foreground pt-1">
                Action plan:{" "}
                <span className="text-foreground">
                  {(observation.action_plan_status || "open") === "closed" ? "Closed" : "Open"}
                </span>
                {observation.action_task_id && (
                  <>
                    {" · "}
                    <a
                      href={`/tasks/${observation.action_task_id}`}
                      className="text-primary hover:underline"
                    >
                      {observation.action_task_id}
                    </a>
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="px-5 py-5 space-y-5">
          {FIELD_DEFS.map(({ id, label }) => {
            const isMissing = missing.includes(id);
            const value = (editing ? draft[id] : observation[id]) || "";
            return (
              <section key={id}>
                <h3 className={cn(
                  "text-[11px] mono uppercase tracking-wide font-semibold mb-2",
                  isMissing ? "text-amber-800" : "text-ink",
                )}>
                  {label}
                  {isMissing ? " · required" : ""}
                </h3>
                {editing ? (
                  <textarea
                    rows={5}
                    value={value}
                    onChange={(e) => setField(id, e.target.value)}
                    className={cn(
                      "w-full border bg-background px-3 py-2 text-sm leading-relaxed",
                      isMissing ? "border-amber-400" : "border-border",
                    )}
                  />
                ) : (
                  <div className="text-sm leading-relaxed whitespace-pre-wrap text-foreground/90">
                    {value || "—"}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      )}

      {contOnly.length > 0 && (
        <div className="px-5 pb-5 border-t border-border pt-4 space-y-4">
          <div className="text-[10px] mono uppercase tracking-wide text-muted-foreground">
            Continuation slides / annexure tables
          </div>
          {contOnly.map((cont, ci) => (
            <div key={`cont-${ci}`} className="space-y-2">
              <div className="text-xs font-medium text-foreground/80">
                {cont.slide_label ? `${cont.slide_label} · ` : ""}
                {cont.title || observation.title}
                {cont.page ? ` · p.${cont.page}` : ""}
              </div>
              {(cont.tables || []).map((t, ti) => (
                <PdfTable key={`cont-${ci}-${ti}`} table={t} />
              ))}
            </div>
          ))}
        </div>
      )}
    </article>
  );
}

function cloneTables(tables) {
  return (tables || []).map((t) => ({
    page: t.page,
    headers: [...(t.headers || [])],
    rows: (t.rows || []).map((row) => [...(row || [])]),
    html: t.html,
  }));
}

function sectionTables(section) {
  const fromBlocks = (section?.blocks || []).filter((b) => b.type === "table");
  if (fromBlocks.length) return cloneTables(fromBlocks);
  return cloneTables(section?.tables || []);
}

function PdfTable({ table, editable = false, onChange }) {
  const headers = table?.headers || [];
  const rows = table?.rows || [];

  if (!editable && table?.html && (!headers.length || !rows.length)) {
    return (
      <div
        className="aor-pdf-table-wrap my-4 overflow-x-auto"
        dangerouslySetInnerHTML={{ __html: table.html }}
      />
    );
  }
  if (!headers.length && !rows.length) return null;

  const setHeader = (ci, value) => {
    if (!onChange) return;
    const nextHeaders = headers.map((h, i) => (i === ci ? value : h));
    onChange({ ...table, headers: nextHeaders, html: undefined });
  };

  const setCell = (ri, ci, value) => {
    if (!onChange) return;
    const nextRows = rows.map((row, i) => {
      if (i !== ri) return row;
      const width = Math.max(headers.length, (row || []).length, ci + 1);
      const next = Array.from({ length: width }, (_, j) => (row || [])[j] || "");
      next[ci] = value;
      return next;
    });
    onChange({ ...table, rows: nextRows, html: undefined });
  };

  const addRow = () => {
    if (!onChange) return;
    const width = headers.length || (rows[0] || []).length || 1;
    onChange({
      ...table,
      rows: [...rows, Array.from({ length: width }, () => "")],
      html: undefined,
    });
  };

  const removeRow = (ri) => {
    if (!onChange) return;
    onChange({
      ...table,
      rows: rows.filter((_, i) => i !== ri),
      html: undefined,
    });
  };

  return (
    <div className="aor-pdf-table-wrap my-4 overflow-x-auto border border-border">
      <table className="aor-pdf-table w-full text-sm">
        <thead>
          <tr>
            {headers.map((h, i) => (
              <th key={`h-${i}`}>
                {editable ? (
                  <input
                    value={h || ""}
                    onChange={(e) => setHeader(i, e.target.value)}
                    className="w-full min-w-[6rem] bg-transparent border border-border/70 px-1.5 py-1 text-[10px] mono uppercase font-semibold"
                    aria-label={`Header column ${i + 1}`}
                  />
                ) : (
                  h || "—"
                )}
              </th>
            ))}
            {editable ? <th className="w-16 text-center">Row</th> : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, ri) => (
            <tr key={`r-${ri}`}>
              {(headers.length ? headers : row || []).map((_, ci) => (
                <td key={`c-${ri}-${ci}`}>
                  {editable ? (
                    <textarea
                      rows={Math.min(4, Math.max(1, String((row || [])[ci] || "").split("\n").length))}
                      value={(row || [])[ci] || ""}
                      onChange={(e) => setCell(ri, ci, e.target.value)}
                      className="w-full min-w-[6rem] bg-background border border-border/70 px-1.5 py-1 text-sm leading-relaxed resize-y"
                      aria-label={`Row ${ri + 1} column ${ci + 1}`}
                    />
                  ) : (
                    <span className="whitespace-pre-wrap">{(row || [])[ci] || ""}</span>
                  )}
                </td>
              ))}
              {editable ? (
                <td className="align-middle text-center">
                  <button
                    type="button"
                    onClick={() => removeRow(ri)}
                    className="text-[10px] mono uppercase text-muted-foreground hover:text-rose-700"
                    title="Remove row"
                  >
                    Del
                  </button>
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
      {editable ? (
        <div className="px-3 py-2 border-t border-border">
          <SecondaryButton type="button" onClick={addRow}>
            Add row
          </SecondaryButton>
        </div>
      ) : null}
    </div>
  );
}

function SectionRichContent({ section }) {
  const blocks = section?.blocks?.length
    ? section.blocks
    : [
        ...(section?.content ? [{ type: "text", text: section.content }] : []),
        ...((section?.tables || []).map((t) => ({ type: "table", ...t }))),
      ];

  if (!blocks.length) {
    return <div className="text-sm text-muted-foreground">—</div>;
  }

  return (
    <div className="space-y-3">
      {blocks.map((block, idx) => {
        if (block.type === "table") {
          return <PdfTable key={`tbl-${idx}`} table={block} />;
        }
        return (
          <div key={`txt-${idx}`} className="text-sm leading-relaxed whitespace-pre-wrap text-foreground/90">
            {block.text || ""}
          </div>
        );
      })}
    </div>
  );
}

function SectionBlock({ section, onSave, saving }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(section?.content || "");
  const [draftTables, setDraftTables] = useState(() => sectionTables(section));
  const [note, setNote] = useState("");

  useEffect(() => {
    setDraft(section?.content || "");
    setDraftTables(sectionTables(section));
    setEditing(false);
    setNote("");
  }, [section]);

  if (!section) return null;

  const updateTable = (index, nextTable) => {
    setDraftTables((prev) => prev.map((t, i) => (i === index ? nextTable : t)));
  };

  const cancel = () => {
    setDraft(section.content || "");
    setDraftTables(sectionTables(section));
    setEditing(false);
    setNote("");
  };

  const save = async () => {
    await onSave(section.id, draft, note, draftTables);
    setEditing(false);
    setNote("");
  };

  return (
    <section id={`section-${section.id}`} className="scroll-mt-24 mb-10" data-testid={`aor-section-${section.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b-2 border-ink pb-2 mb-4">
        <h2 className="text-lg font-semibold">{section.title}</h2>
        {section.kind !== "observations" && (
          <div className="flex gap-2">
            {!editing ? (
              <SecondaryButton type="button" onClick={() => setEditing(true)}>
                <Pencil size={12} /> Edit
              </SecondaryButton>
            ) : (
              <>
                <SecondaryButton type="button" onClick={cancel}>
                  <X size={12} /> Cancel
                </SecondaryButton>
                <PrimaryButton type="button" onClick={save} disabled={saving}>
                  <Save size={12} /> {saving ? "Saving…" : "Save"}
                </PrimaryButton>
              </>
            )}
          </div>
        )}
      </div>

      {section.kind === "observations" ? (
        <p className="text-sm text-muted-foreground mb-4">{section.content}</p>
      ) : editing ? (
        <div className="space-y-4">
          <label className="block text-[10px] mono uppercase text-muted-foreground">
            Narrative text
            <textarea
              rows={Math.min(10, Math.max(3, (draft || "").split("\n").length + 1))}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              className="mt-1 w-full border border-border bg-background px-3 py-2 text-sm leading-relaxed font-sans"
            />
          </label>
          {draftTables.length > 0 && (
            <div className="space-y-3">
              <div className="text-[10px] mono uppercase text-muted-foreground">
                Tables (editable cells)
              </div>
              {draftTables.map((t, i) => (
                <PdfTable
                  key={`edit-tbl-${i}`}
                  table={t}
                  editable
                  onChange={(next) => updateTable(i, next)}
                />
              ))}
            </div>
          )}
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Change note (version history)"
            className="w-full border border-border px-2 py-1.5 text-xs"
          />
        </div>
      ) : (
        <SectionRichContent section={section} />
      )}
    </section>
  );
}

const FALLBACK_TOC = [
  { id: "background", title: "Background", kind: "narrative" },
  { id: "risk_rating_methodology", title: "Risk rating methodology", kind: "narrative" },
  { id: "report_distribution_list", title: "Report distribution list", kind: "narrative" },
  { id: "audit_scope", title: "Audit scope", kind: "narrative" },
  { id: "sampling_summary", title: "Sampling summary", kind: "narrative" },
  { id: "key_metrics_snapshot", title: "Key metrics snapshot", kind: "narrative" },
  { id: "summary_of_observations", title: "Summary of observations and recommendations", kind: "narrative" },
  { id: "area_wise_summary", title: "Area wise summary of observations and recommendations", kind: "narrative" },
  { id: "detailed_observations", title: "Detailed observations and recommendations", kind: "observations" },
  { id: "action_taken_report", title: "Action taken report", kind: "narrative" },
];

export default function AuditObservationReportView({
  report,
  onSaveObservation,
  onSaveMeta,
  onSaveSection,
  saving,
}) {
  const [editingCover, setEditingCover] = useState(false);
  const [draftMeta, setDraftMeta] = useState({});
  const [metaNote, setMetaNote] = useState("");

  useEffect(() => {
    setDraftMeta({
      entity: report?.entity || "",
      location: report?.location || "",
      period: report?.period || "",
      report_no: report?.report_no || "",
      auditor: report?.auditor || "",
      draft_date: report?.draft_date || "",
      final_date: report?.final_date || "",
    });
    setEditingCover(false);
    setMetaNote("");
  }, [report]);

  const toc = useMemo(() => {
    const items = report?.toc?.length ? report.toc : FALLBACK_TOC;
    return items;
  }, [report]);

  const sectionsById = useMemo(() => {
    const map = {};
    (report?.sections || []).forEach((s) => { map[s.id] = s; });
    return map;
  }, [report]);

  const grouped = useMemo(() => {
    const map = new Map();
    (report?.observations || []).forEach((obs) => {
      const area = obs.area || "General";
      if (!map.has(area)) map.set(area, []);
      map.get(area).push(obs);
    });
    return map;
  }, [report]);

  const saveMeta = async () => {
    await onSaveMeta({ ...draftMeta, change_note: metaNote });
    setEditingCover(false);
    setMetaNote("");
  };

  if (!report) return null;

  return (
    <div
      className="bg-[#faf9f7] border border-border shadow-inner rounded-sm"
      data-testid="aor-editable-report-page"
    >
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10 md:py-14 bg-white min-h-[70vh] shadow-sm">
        <div className="flex justify-end mb-4">
          {!editingCover ? (
            <SecondaryButton type="button" onClick={() => setEditingCover(true)}>
              <Pencil size={12} /> Edit cover
            </SecondaryButton>
          ) : (
            <div className="flex flex-col items-end gap-2 w-full max-w-md ml-auto">
              <input
                value={metaNote}
                onChange={(e) => setMetaNote(e.target.value)}
                placeholder="Change note for cover edits"
                className="w-full border border-border px-2 py-1.5 text-xs"
              />
              <div className="flex gap-2">
                <SecondaryButton type="button" onClick={() => setEditingCover(false)}><X size={12} /> Cancel</SecondaryButton>
                <PrimaryButton type="button" onClick={saveMeta} disabled={saving}><Save size={12} /> Save cover</PrimaryButton>
              </div>
            </div>
          )}
        </div>

        <ReportCover
          report={report}
          editing={editingCover}
          draftMeta={draftMeta}
          setDraftMeta={setDraftMeta}
        />

        <nav
          id="section-toc"
          className="mb-12 grid grid-cols-1 md:grid-cols-[160px_1fr] gap-6 items-start"
          data-testid="aor-full-toc"
        >
          <div className="text-xl font-semibold leading-tight pt-1">
            Table of<br />contents
          </div>
          <ul className="border-l-[3px] border-warn pl-5 space-y-2.5 text-sm text-foreground/90">
            {toc.map((item) => (
              <li key={item.id}>
                <a
                  href={`#section-${item.id}`}
                  className="hover:text-warn transition-colors"
                >
                  — {item.title}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        {toc.map((item) => {
          const section = sectionsById[item.id] || {
            id: item.id,
            title: item.title,
            kind: item.kind || "narrative",
            content: "",
          };

          if (item.id === "detailed_observations" || section.kind === "observations") {
            return (
              <div key={item.id}>
                <SectionBlock section={section} onSave={onSaveSection} saving={saving} />
                <div className="space-y-8 mb-12">
                  {[...grouped.entries()].map(([area, obsList]) => (
                    <div key={area}>
                      <h3 className="text-sm mono uppercase tracking-wide text-warn mb-4 pb-1 border-b border-border">
                        {area}
                      </h3>
                      <div className="space-y-6">
                        {obsList.map((obs) => (
                          <ObservationBlock
                            key={obs.id}
                            observation={obs}
                            onSave={onSaveObservation}
                            saving={saving}
                          />
                        ))}
                      </div>
                    </div>
                  ))}
                  {!(report.observations || []).length && (
                    <p className="text-sm text-muted-foreground text-center py-8">
                      No observations parsed yet. Use “Re-convert from PDF” to extract the report content.
                    </p>
                  )}
                </div>
              </div>
            );
          }

          return (
            <SectionBlock
              key={item.id}
              section={section}
              onSave={onSaveSection}
              saving={saving}
            />
          );
        })}

        <footer className="mt-12 pt-6 border-t border-border text-[10px] mono text-muted-foreground text-center">
          Editable webpage · Version {report.version} · Source: {report.source_filename}
        </footer>
      </div>
    </div>
  );
}
