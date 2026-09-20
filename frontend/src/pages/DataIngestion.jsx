import React, { useCallback, useEffect, useState } from "react";
import { api, apiErrorMessage, fmtINR, fmtNum } from "@/lib/api";
import { entityName } from "@/lib/entities";
import { SectionHeader, Card, CardHeader, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { toast } from "sonner";
import {
  Upload, FileSpreadsheet, CheckCircle2, AlertTriangle, XCircle,
  ArrowRight, ArrowLeft, Database, ClipboardCheck, FileSearch, Rocket
} from "lucide-react";
import { cn } from "@/lib/utils";

const STEPS = [
  { id: 1, label: "Upload", icon: Upload },
  { id: 2, label: "Mapping", icon: FileSearch },
  { id: 3, label: "Review", icon: ClipboardCheck },
  { id: 4, label: "Commit", icon: Database },
];

const FILE_SLOTS = [
  { type: "main", label: "Main.xlsx", hint: "Entity-level ageing summary (13 units)" },
  { type: "ppt", label: "PPT.xlsx", hint: "Presentation party register (~307 parties)" },
  { type: "partywise", label: "Partywise.xlsx", hint: "Full party register (~4000 parties)", required: true },
];

function StatusChip({ status }) {
  const map = {
    pass: "bg-emerald-50 text-good border-emerald-200",
    warn: "bg-amber-50 text-warn border-amber-200",
    fail: "bg-red-50 text-crit border-red-200",
    match: "bg-emerald-50 text-good border-emerald-200",
    created: "bg-secondary/60 text-muted-foreground border-border",
    validated: "bg-primary/5 text-primary border-primary/20",
    committed: "bg-emerald-50 text-good border-emerald-200",
  };
  return (
    <span className={cn("mono inline-flex items-center px-2 py-0.5 text-[10px] uppercase border", map[status] || map.created)}>
      {status}
    </span>
  );
}

function StepBar({ step }) {
  return (
    <div className="flex items-center gap-2 mb-8">
      {STEPS.map((s, i) => {
        const Icon = s.icon;
        const active = step === s.id;
        const done = step > s.id;
        return (
          <React.Fragment key={s.id}>
            <div className={cn(
              "flex items-center gap-2 px-4 py-2 border text-sm",
              active && "border-primary bg-primary text-primary-foreground",
              done && "border-emerald-500 bg-emerald-50 text-emerald-800",
              !active && !done && "border-border text-muted-foreground"
            )}>
              {done ? <CheckCircle2 className="w-4 h-4" /> : <Icon className="w-4 h-4" />}
              <span className="mono text-[11px] uppercase tracking-wider">{s.label}</span>
            </div>
            {i < STEPS.length - 1 && <ArrowRight className="w-4 h-4 text-muted-foreground/50 shrink-0" />}
          </React.Fragment>
        );
      })}
    </div>
  );
}

function UploadSlot({ slot, uploaded, onUpload, loading }) {
  const inputRef = React.useRef(null);
  const handleChange = (e) => {
    const file = e.target.files?.[0];
    if (file) onUpload(slot.type, file);
    e.target.value = "";
  };

  return (
    <div className={cn(
      "border-2 border-dashed p-6 flex flex-col gap-3 transition-colors",
      uploaded ? "border-emerald-300 bg-emerald-50/30" : "border-border hover:border-primary/40"
    )}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <FileSpreadsheet className={cn("w-8 h-8", uploaded ? "text-good" : "text-muted-foreground")} />
          <div>
            <div className="font-medium flex items-center gap-2">
              {slot.label}
              {slot.required && <span className="mono text-[9px] text-crit uppercase">Required</span>}
            </div>
            <div className="text-xs text-muted-foreground mt-0.5">{slot.hint}</div>
          </div>
        </div>
        {uploaded && <CheckCircle2 className="w-5 h-5 text-good shrink-0" />}
      </div>
      {uploaded ? (
        <div className="text-xs mono text-muted-foreground bg-card border border-border px-3 py-2 space-y-1">
          <div>
            {uploaded.filename} · {fmtNum(uploaded.row_count)} rows · {uploaded.mapping_coverage_pct?.toFixed?.(1) ?? uploaded.mapping_coverage_pct}% auto-mapped
          </div>
          <div className="text-[10px] uppercase text-muted-foreground/80">
            Staged only — not written to database until commit
          </div>
          {uploaded.prior_commit_warning && (
            <div className="text-[10px] text-amber-800 bg-amber-50 border border-amber-200 px-2 py-1.5 normal-case tracking-normal">
              {uploaded.prior_commit_warning}
            </div>
          )}
        </div>
      ) : (
        <div className="text-xs text-muted-foreground mono">No file uploaded</div>
      )}
      <button
        type="button"
        disabled={loading}
        onClick={() => inputRef.current?.click()}
        className="self-start px-4 py-2 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider hover:bg-primary disabled:opacity-50"
      >
        {uploaded ? "Replace file" : "Choose file"}
      </button>
      <input ref={inputRef} type="file" accept=".xlsx,.xls" className="hidden" onChange={handleChange} />
    </div>
  );
}

function MappingTable({ mapping }) {
  if (!mapping?.files) return null;
  return (
    <div className="space-y-6">
      {Object.entries(mapping.files).map(([ftype, fileData]) => (
        <Card key={ftype}>
          <CardHeader eyebrow={ftype.toUpperCase()} title={fileData.filename || ftype} />
          <div className="p-5 space-y-4">
            <div className="grid grid-cols-3 gap-4">
              <KpiTile label="Rows parsed" value={fmtNum(fileData.row_count)} tone="info" />
              <KpiTile label="Mapping coverage" value={`${fileData.mapping?.coverage_pct ?? 0}%`} tone={fileData.mapping?.coverage_pct >= 90 ? "good" : "warn"} />
              <KpiTile label="Unmapped columns" value={fmtNum(fileData.mapping?.unmapped_excel_columns?.length ?? 0)} tone="ink" />
            </div>
            <div className="overflow-x-auto">
              <table className="tbl w-full text-sm">
                <thead>
                  <tr>
                    <th>DB Field</th>
                    <th>Excel Column</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {(fileData.mapping?.matched || []).map((f) => (
                    <tr key={f.db_field}>
                      <td className="mono text-[11px] font-medium">{f.db_field}</td>
                      <td>{f.excel_column || "-"}</td>
                      <td>
                        {f.status === "mapped" ? (
                          <span className="text-good flex items-center justify-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> Mapped</span>
                        ) : (
                          <span className="text-crit flex items-center justify-center gap-1"><XCircle className="w-3.5 h-3.5" /> Missing</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {fileData.mapping?.unmapped_excel_columns?.length > 0 && (
              <div className="text-xs text-muted-foreground mono">
                Unmapped Excel headers: {fileData.mapping.unmapped_excel_columns.join(", ")}
              </div>
            )}
          </div>
        </Card>
      ))}
      {mapping.recommended_source && (
        <div className="text-sm text-muted-foreground bg-primary/5 border border-primary/20 px-4 py-3">
          Recommended party source: <strong className="mono uppercase">{mapping.recommended_source}</strong>
        </div>
      )}
    </div>
  );
}

function formatSampleValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") {
    return Number.isInteger(value) ? fmtNum(value) : fmtINR(value);
  }
  return String(value);
}

function MappingSnapshot({ snapshot }) {
  if (!snapshot?.files?.length) return null;
  return (
    <div className="space-y-6" data-testid="ingestion-mapping-snapshot">
      {snapshot.files.map((file) => {
        const previewCols = (file.column_flows || [])
          .filter((f) => f.status === "mapped")
          .map((f) => f.db_field);
        const identityCols = ["entity_name", "entity", "party", "tcode"].filter(
          (c) => (file.sample_rows?.[0] || {})[c] !== undefined && !previewCols.includes(c)
        );
        const tableCols = [...identityCols, ...previewCols].slice(0, 10);
        return (
          <Card key={file.file_type}>
            <CardHeader
              eyebrow="Excel → Database"
              title={`${file.filename || file.file_type} column flow`}
            />
            <div className="p-5 space-y-5">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <KpiTile label="Rows" value={fmtNum(file.row_count)} tone="info" />
                <KpiTile
                  label="Coverage"
                  value={`${file.coverage_pct ?? 0}%`}
                  tone={file.coverage_pct >= 90 ? "good" : "warn"}
                />
                <KpiTile
                  label="Mapped fields"
                  value={`${file.mapped_fields}/${file.total_fields}`}
                  tone="ink"
                />
                <KpiTile
                  label="Unmapped Excel"
                  value={fmtNum(file.unmapped_excel_columns?.length ?? 0)}
                  tone={file.unmapped_excel_columns?.length ? "warn" : "good"}
                />
              </div>

              <div>
                <div className="mono text-[10px] uppercase tracking-wider text-muted-foreground mb-2">
                  Column mapping snapshot
                </div>
                <div className="overflow-x-auto border border-border">
                  <table className="tbl w-full text-sm">
                    <thead>
                      <tr>
                        <th className="text-left">Excel column</th>
                        <th className="w-10 text-center">→</th>
                        <th className="text-left">Database field</th>
                        <th>Status</th>
                        <th className="text-left">Sample values</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(file.column_flows || []).map((flow) => (
                        <tr key={`${file.file_type}-${flow.db_field}`}>
                          <td className="text-left font-medium">
                            {flow.excel_column || <span className="text-muted-foreground">—</span>}
                          </td>
                          <td className="text-center text-muted-foreground">→</td>
                          <td className="text-left mono text-[11px] font-medium">{flow.db_field}</td>
                          <td>
                            {flow.status === "mapped" ? (
                              <span className="text-good inline-flex items-center gap-1 justify-center">
                                <CheckCircle2 className="w-3.5 h-3.5" /> Mapped
                              </span>
                            ) : (
                              <span className="text-crit inline-flex items-center gap-1 justify-center">
                                <XCircle className="w-3.5 h-3.5" /> Missing
                              </span>
                            )}
                          </td>
                          <td className="text-left text-xs text-muted-foreground mono">
                            {(flow.sample_values || []).length
                              ? flow.sample_values.map(formatSampleValue).join(" · ")
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {file.sample_rows?.length > 0 && (
                <div>
                  <div className="mono text-[10px] uppercase tracking-wider text-muted-foreground mb-2">
                    Data preview — first {file.sample_rows.length} rows as database records
                  </div>
                  <div className="overflow-x-auto border border-border">
                    <table className="tbl w-full text-sm">
                      <thead>
                        <tr>
                          {tableCols.map((col) => (
                            <th key={col} className="mono text-[10px]">{col}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {file.sample_rows.map((row, idx) => (
                          <tr key={idx}>
                            {tableCols.map((col) => (
                              <td key={col} className="text-xs">
                                {formatSampleValue(row[col])}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {file.unmapped_excel_columns?.length > 0 && (
                <div className="text-xs text-muted-foreground mono">
                  Unmapped Excel headers: {file.unmapped_excel_columns.join(", ")}
                </div>
              )}
            </div>
          </Card>
        );
      })}
    </div>
  );
}

function ReviewReport({ report }) {
  if (!report) return null;
  const tone = report.status === "pass" ? "good" : report.status === "warn" ? "warn" : "crit";
  const detail = report.summary_detail;
  const checklist = detail?.checklist || [];
  const fileLines = detail?.files || Object.entries(report.files || {}).map(([ft, meta]) => ({
    file_type: ft,
    filename: meta.filename,
    rows: meta.row_count,
    coverage_pct: meta.mapping_coverage_pct,
  }));
  const findings = (report.issues || []).filter((i) => i.severity !== "info");
  const infos = (report.issues || []).filter((i) => i.severity === "info");

  return (
    <div className="space-y-6" data-testid="ingestion-review-report">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <KpiTile label="Quality score" value={`${report.overall_score}/100`} tone={tone} />
        <KpiTile
          label="Rows in scope"
          value={fmtNum(report.quality?.total_rows ?? report.mapping_snapshot?.total_rows)}
          tone="info"
        />
        <KpiTile
          label="DQ formula gate"
          value={
            report.dq_gate?.blocked
              ? `BLOCKED (${report.dq_gate?.critical || 0})`
              : (report.dq_gate?.gate_status || (report.quality?.party_source_present === false ? "n/a" : "-"))
          }
          tone={report.dq_gate?.blocked ? "crit" : report.dq_gate?.critical ? "warn" : "good"}
        />
        <KpiTile
          label="Ready to commit"
          value={report.ready_to_commit ? "Yes" : "No"}
          tone={report.ready_to_commit ? "good" : "crit"}
        />
      </div>

      <Card>
        <CardHeader eyebrow="Summary" title="Validation summary" />
        <div className="p-5 space-y-5">
          <p className="text-sm text-foreground/90">{report.summary}</p>

          {fileLines.length > 0 && (
            <div>
              <div className="mono text-[10px] uppercase tracking-wider text-muted-foreground mb-2">
                Files in this session
              </div>
              <div className="overflow-x-auto border border-border">
                <table className="tbl w-full text-sm">
                  <thead>
                    <tr>
                      <th className="text-left">File</th>
                      <th>Type</th>
                      <th>Rows</th>
                      <th>Mapping</th>
                      <th>Role</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fileLines.map((f) => (
                      <tr key={f.file_type}>
                        <td className="text-left font-medium">{f.filename || f.file_type}</td>
                        <td className="mono text-[11px] uppercase">{f.file_type}</td>
                        <td>{fmtNum(f.rows)}</td>
                        <td>{f.coverage_pct ?? 0}%</td>
                        <td className="mono text-[10px] uppercase text-muted-foreground">
                          {f.role || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {checklist.length > 0 && (
            <div>
              <div className="mono text-[10px] uppercase tracking-wider text-muted-foreground mb-2">
                Readiness checklist
              </div>
              <div className="divide-y divide-border border border-border">
                {checklist.map((item) => (
                  <div key={item.id} className="px-4 py-2.5 flex items-start gap-3 text-sm">
                    {item.ok ? (
                      <CheckCircle2 className="w-4 h-4 text-good shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-4 h-4 text-crit shrink-0 mt-0.5" />
                    )}
                    <div className="flex-1">
                      <div className="font-medium">{item.label}</div>
                      <div className="text-xs text-muted-foreground mono mt-0.5">{item.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {detail?.notes?.length > 0 && (
            <ul className="text-xs text-muted-foreground space-y-1 list-disc pl-4">
              {detail.notes.map((note, i) => (
                <li key={i}>{note}</li>
              ))}
            </ul>
          )}
        </div>
        {report.dq_gate?.blocked && (
          <div className="px-5 pb-4 text-sm text-crit border-t border-red-100 bg-red-50/40 py-3">
            Commit is blocked until critical formula identity breaks are fixed in the source Excel
            (Σ buckets = total, net O/s identity, residual identity). See DQ critical samples below.
          </div>
        )}
      </Card>

      <MappingSnapshot snapshot={report.mapping_snapshot} />

      {report.dq_critical_samples?.length > 0 && (
        <Card>
          <CardHeader eyebrow="DQ gate" title={`${report.dq_critical_samples.length} critical formula samples`} />
          <div className="divide-y divide-border max-h-56 overflow-y-auto">
            {report.dq_critical_samples.map((e, i) => (
              <div key={e.id || i} className="px-5 py-2 text-xs text-foreground/80">
                <span className="mono text-[10px] uppercase text-crit mr-2">{e.code}</span>
                {e.party}: {e.message}
              </div>
            ))}
          </div>
        </Card>
      )}

      {findings.length > 0 && (
        <Card>
          <CardHeader eyebrow="Issues" title={`${findings.length} findings`} />
          <div className="divide-y divide-border">
            {findings.map((issue, i) => (
              <div key={i} className="px-5 py-3 flex items-start gap-3 text-sm">
                {issue.severity === "critical" ? (
                  <XCircle className="w-4 h-4 text-red-500 shrink-0 mt-0.5" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                )}
                <div>
                  <span className="mono text-[10px] uppercase text-muted-foreground mr-2">{issue.severity}</span>
                  {issue.message}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {infos.length > 0 && (
        <Card>
          <CardHeader eyebrow="Notes" title={`${infos.length} validation notes`} />
          <div className="divide-y divide-border">
            {infos.map((issue, i) => (
              <div key={i} className="px-5 py-2.5 text-sm text-muted-foreground">
                {issue.message}
              </div>
            ))}
          </div>
        </Card>
      )}

      {report.reconciliation?.main_vs_partywise?.length > 0 && (
        <Card>
          <CardHeader eyebrow="Reconciliation" title="Main.xlsx vs Partywise aggregate" />
          <div className="overflow-x-auto">
            <table className="tbl w-full text-sm">
              <thead>
                <tr>
                  <th>Entity</th>
                  <th>Main Total</th>
                  <th>Partywise Total</th>
                  <th>Variance</th>
                  <th>Variance %</th>
                  <th>Parties</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {report.reconciliation.main_vs_partywise.map((r) => (
                  <tr key={r.entity_code}>
                    <td className="text-left">
                      <div className="font-medium">{r.entity_name}</div>
                      <div className="mono text-[10px] text-muted-foreground">{r.entity_code}</div>
                    </td>
                    <td>{fmtINR(r.main_total)}</td>
                    <td>{fmtINR(r.partywise_total)}</td>
                    <td>{fmtINR(r.variance)}</td>
                    <td>{r.variance_pct}%</td>
                    <td>{r.party_count}</td>
                    <td><StatusChip status={r.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {report.reconciliation?.ppt_subset_check && (
        <Card>
          <CardHeader eyebrow="Cross-check" title="PPT ⊆ Partywise coverage" />
          <div className="p-5 grid grid-cols-3 gap-4">
            <KpiTile label="PPT rows" value={fmtNum(report.reconciliation.ppt_subset_check.ppt_rows)} tone="info" />
            <KpiTile label="Missing in Partywise" value={fmtNum(report.reconciliation.ppt_subset_check.missing_in_partywise)} tone="warn" />
            <KpiTile label="Coverage" value={`${report.reconciliation.ppt_subset_check.coverage_pct}%`} tone="good" />
          </div>
        </Card>
      )}

      {report.sample_parties?.length > 0 && (
        <Card>
          <CardHeader eyebrow="Sample" title="First 5 parsed parties" />
          <div className="overflow-x-auto">
            <table className="tbl w-full text-sm">
              <thead>
                <tr>
                  <th>Entity</th>
                  <th>Party</th>
                  <th>TCode</th>
                  <th>Total</th>
                  <th>Net O/S</th>
                </tr>
              </thead>
              <tbody>
                {report.sample_parties.map((p, i) => (
                  <tr key={i}>
                    <td className="text-sm text-foreground/80">{entityName(p)}</td>
                    <td className="text-left max-w-[200px] truncate">{p.party}</td>
                    <td className="mono text-[11px]">{p.tcode}</td>
                    <td>{fmtINR(p.total)}</td>
                    <td>{fmtINR(p.net_os)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

export default function DataIngestion() {
  const [step, setStep] = useState(1);
  const [schema, setSchema] = useState(null);
  const [sessionId, setSessionId] = useState(null);
  const [uploads, setUploads] = useState({});
  const [mapping, setMapping] = useState(null);
  const [report, setReport] = useState(null);
  const [commitResult, setCommitResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [uploadingType, setUploadingType] = useState(null);

  useEffect(() => {
    api.get("/ingestion/schema").then((r) => setSchema(r.data)).catch(() => toast.error("Failed to load schema"));
  }, []);

  const initSession = useCallback(async () => {
    if (sessionId) return sessionId;
    const r = await api.post("/ingestion/session");
    setSessionId(r.data.session_id);
    return r.data.session_id;
  }, [sessionId]);

  const handleUpload = async (fileType, file) => {
    setUploadingType(fileType);
    try {
      const sid = await initSession();
      const form = new FormData();
      form.append("file_type", fileType);
      form.append("file", file);
      const r = await api.post(`/ingestion/upload/${sid}`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setUploads((prev) => ({
        ...prev,
        [fileType]: {
          filename: r.data.filename,
          row_count: r.data.row_count,
          mapping_coverage_pct: r.data.mapping_coverage_pct,
          prior_commit_warning: r.data.prior_commit_warning?.message || null,
        },
      }));
      if (r.data.prior_commit_warning?.message) {
        toast.warning(r.data.prior_commit_warning.message);
      } else {
        toast.success(`${file.name} uploaded (${r.data.row_count} rows)`);
      }
    } catch (e) {
      toast.error(apiErrorMessage(e, "Upload failed"));
    } finally {
      setUploadingType(null);
    }
  };

  const loadMapping = async () => {
    if (!sessionId) return toast.error("Upload at least one file first");
    setLoading(true);
    try {
      const r = await api.get(`/ingestion/mapping/${sessionId}`);
      setMapping(r.data);
      setStep(2);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load mapping"));
    } finally {
      setLoading(false);
    }
  };

  const runValidation = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const r = await api.post(`/ingestion/validate/${sessionId}`);
      setReport(r.data);
      setStep(3);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Validation failed"));
    } finally {
      setLoading(false);
    }
  };

  const runCommit = async () => {
    if (!sessionId || !report?.ready_to_commit) return;
    setLoading(true);
    try {
      const r = await api.post(`/ingestion/commit/${sessionId}`);
      setCommitResult(r.data);
      setStep(4);
      toast.success(r.data.message);
    } catch (e) {
      const detail = e.response?.data?.detail;
      const msg = apiErrorMessage(e, "Commit failed");
      toast.error(msg);
      if (typeof detail === "object" && detail?.code === "dq_gate_blocked") {
        // Refresh validation view with gate context if still on step 3
        setReport((prev) =>
          prev
            ? {
                ...prev,
                ready_to_commit: false,
                dq_gate: detail.summary,
                dq_critical_samples: detail.exceptions || [],
                summary: detail.message,
              }
            : prev
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const resetWizard = async () => {
    setStep(1);
    setSessionId(null);
    setUploads({});
    setMapping(null);
    setReport(null);
    setCommitResult(null);
  };

  const uploadedCount = Object.keys(uploads).length;
  const hasPartyFile = Boolean(uploads.partywise || uploads.ppt);
  // Any single staged file can proceed to mapping + review; commit still requires party file + validation.
  const canProceedUpload = uploadedCount > 0;

  if (!schema) return <Loading />;

  return (
    <div data-testid="data-ingestion" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Configuration"
        title="Excel Data Ingestion"
        right={
          <div className="flex gap-2">
            <a
              href="/agents?agent=ingestion"
              className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
            >
              DQ agent
            </a>
            <button
              type="button"
              onClick={resetWizard}
              className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
            >
              New session
            </button>
          </div>
        }
      />

      <StepBar step={step} />

      {step === 1 && (
        <div className="space-y-6">
          <Card className="p-5">
            <p className="text-sm text-muted-foreground mb-2">
              Upload one or more Phoenix Mills receivables Excel files. Files are staged in this session only —
              nothing is written to the live database until you complete Mapping → Review and click
              <span className="font-medium text-foreground"> Push to database</span>.
            </p>
            <p className="text-xs text-muted-foreground mb-4 mono uppercase tracking-wide">
              Tip: after any single upload you can review auto-mapping immediately. Commit still needs Partywise.xlsx (or PPT.xlsx).
            </p>
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              {FILE_SLOTS.map((slot) => (
                <UploadSlot
                  key={slot.type}
                  slot={slot}
                  uploaded={uploads[slot.type]}
                  onUpload={handleUpload}
                  loading={uploadingType === slot.type}
                />
              ))}
            </div>
          </Card>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="text-xs text-muted-foreground">
              {uploadedCount === 0
                ? "Upload at least one Excel file to continue."
                : hasPartyFile
                  ? `${uploadedCount} file(s) staged · party source present — mapping & commit path available.`
                  : `${uploadedCount} file(s) staged · mapping/review available now; add Partywise or PPT before commit.`}
            </div>
            <button
              type="button"
              disabled={!canProceedUpload || loading}
              onClick={loadMapping}
              data-testid="ingestion-review-mapping"
              className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider hover:bg-primary disabled:opacity-40 self-end"
            >
              Review mapping <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-6">
          {!hasPartyFile && (
            <div className="text-sm text-warn bg-amber-50 border border-amber-200 px-4 py-3">
              Mapping preview for staged file(s). Upload Partywise.xlsx or PPT.xlsx before you can
              push parties to the database — commit stays blocked until a party source is validated.
            </div>
          )}
          <MappingTable mapping={mapping} />
          <div className="flex justify-between">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="flex items-center gap-2 px-4 py-2 border border-border text-xs mono uppercase hover:bg-secondary/60"
            >
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={runValidation}
              data-testid="ingestion-generate-review"
              className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider hover:bg-primary disabled:opacity-40"
            >
              Generate review report <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-6">
          <ReviewReport report={report} />
          <div className="flex justify-between">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="flex items-center gap-2 px-4 py-2 border border-border text-xs mono uppercase hover:bg-secondary/60"
            >
              <ArrowLeft className="w-4 h-4" /> Back to mapping
            </button>
            <button
              type="button"
              disabled={loading || !report?.ready_to_commit}
              onClick={runCommit}
              className="flex items-center gap-2 px-5 py-2.5 bg-emerald-700 text-white text-xs mono uppercase tracking-wider hover:bg-emerald-800 disabled:opacity-40"
            >
              <Rocket className="w-4 h-4" /> Push to database
            </button>
          </div>
          {!report?.ready_to_commit && (
            <div className="text-sm text-crit bg-red-50 border border-red-200 px-4 py-3 space-y-1">
              <div>
                Data is not ready to commit — nothing has been written to the live database yet.
              </div>
              <div className="text-xs text-crit/90">
                Fix critical mapping issues, clear DQ formula identity breaks, and ensure Partywise.xlsx
                (or PPT.xlsx) is uploaded and validated before Push to database.
              </div>
            </div>
          )}
          {report?.ready_to_commit && (
            <div className="text-sm text-good bg-emerald-50 border border-emerald-200 px-4 py-3">
              Validation passed. Click <strong>Push to database</strong> to write staged parties into the live store.
              Until then, Excel rows remain session-only.
            </div>
          )}
        </div>
      )}

      {step === 4 && commitResult && (
        <Card className="p-8 text-center space-y-4">
          <CheckCircle2 className="w-16 h-16 text-good mx-auto" />
          <h3 className="text-xl font-medium">Database updated successfully</h3>
          <p className="text-sm text-muted-foreground max-w-lg mx-auto">{commitResult.message}</p>
          <div className="grid grid-cols-3 gap-4 max-w-md mx-auto pt-4">
            <KpiTile label="Parties" value={fmtNum(commitResult.parties)} tone="good" />
            <KpiTile label="Exceptions" value={fmtNum(commitResult.exceptions)} tone="warn" />
            <KpiTile label="Tasks" value={fmtNum(commitResult.tasks)} tone="info" />
          </div>
          <div className="pt-4 flex justify-center gap-3">
            <a href="/cfo" className="px-5 py-2.5 bg-primary text-primary-foreground text-xs mono uppercase tracking-wider hover:bg-primary">
              Go to CFO Command Center
            </a>
            <button
              type="button"
              onClick={resetWizard}
              className="px-5 py-2.5 border border-border text-xs mono uppercase hover:bg-secondary/60"
            >
              Ingest another set
            </button>
          </div>
        </Card>
      )}
    </div>
  );
}
