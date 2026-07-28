import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { entityName } from "@/lib/entities";
import {
  Card,
  CardHeader,
  SectionHeader,
  RiskBadge,
  SeverityBadge,
  StatusPill,
  SLAIndicator,
} from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { DataTable } from "@/components/DataTable";
import { ArrowLeft, ChevronRight } from "lucide-react";

export default function CfoInsightDrilldown() {
  const { section, key } = useParams();
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setData(null);
    setError(null);
    api
      .get("/ai/insights/drill", { params: { section, key } })
      .then((r) => setData(r.data))
      .catch((e) => setError(e.response?.data?.detail || "Failed to load insight drill-down"));
  }, [section, key]);

  const columns = useMemo(() => {
    if (!data) return [];
    if (data.row_kind === "exceptions") {
      return [
        { key: "id", label: "Exception", render: (r) => <span className="mono text-[11px] font-medium">{r.id}</span> },
        { key: "control_id", label: "Control", render: (r) => <span className="mono text-[10px] uppercase text-muted-foreground">{r.control_id}</span> },
        { key: "party", label: "Party", render: (r) => <span className="font-medium">{r.party}</span> },
        { key: "entity_name", label: "Entity", render: (r) => <span className="text-sm">{r.entity_name || entityName(r)}</span> },
        { key: "severity", label: "Severity", render: (r) => <SeverityBadge sev={r.severity} /> },
        { key: "risk_band", label: "Risk", render: (r) => <RiskBadge band={r.risk_band} /> },
        {
          key: "net_after_provision",
          label: "Net Exp.",
          align: "right",
          sortable: true,
          render: (r) => fmtINR(r.net_after_provision),
        },
        { key: "status", label: "Status", render: (r) => <StatusPill status={r.status} /> },
      ];
    }
    if (data.row_kind === "tasks") {
      return [
        { key: "id", label: "Task", render: (r) => <span className="mono text-[11px] font-medium">{r.id}</span> },
        { key: "title", label: "Title", render: (r) => <span className="text-sm">{r.title}</span> },
        { key: "department", label: "Dept", render: (r) => <span className="text-sm">{r.department}</span> },
        { key: "current_owner", label: "Owner", render: (r) => <span className="text-sm">{r.current_owner}</span> },
        {
          key: "sla_consumed_pct",
          label: "SLA",
          render: (r) => <SLAIndicator pct={r.sla_consumed_pct} />,
        },
        { key: "escalation_level", label: "Esc", render: (r) => <span className="mono text-[10px]">{r.escalation_level || "-"}</span> },
        { key: "status", label: "Status", render: (r) => <StatusPill status={r.status} /> },
      ];
    }
    return [
      { key: "party", label: "Party", render: (r) => <span className="font-medium">{r.party}</span> },
      { key: "entity_name", label: "Entity", render: (r) => <span className="text-sm">{r.entity_name || entityName(r)}</span> },
      { key: "risk_band", label: "Risk", render: (r) => <RiskBadge band={r.risk_band} /> },
      {
        key: "net_after_provision",
        label: "Net After Prov.",
        align: "right",
        sortable: true,
        render: (r) => fmtINR(r.net_after_provision),
      },
      {
        key: "b_361_730",
        label: "361–730d",
        align: "right",
        render: (r) => fmtINR(r.b_361_730),
      },
      {
        key: "b_above_730",
        label: ">730d",
        align: "right",
        render: (r) => fmtINR(r.b_above_730),
      },
      { key: "reason", label: "Reason", render: (r) => <span className="text-xs text-foreground/80">{r.reason}</span> },
      { key: "ia_remark", label: "IA Remark", render: (r) => <span className="text-xs text-foreground/80">{r.ia_remark}</span> },
    ];
  }, [data]);

  if (error) return <LoadError message={error} />;
  if (!data) return <Loading />;

  return (
    <div className="space-y-6 fade-up" data-testid="cfo-insight-drilldown">
      <div className="space-y-2">
        <Link
          to="/cfo"
          className="mono text-[11px] uppercase text-muted-foreground inline-flex items-center gap-1 hover:text-ink"
        >
          <ArrowLeft size={11} /> Back to CFO
        </Link>
        <div className="flex flex-wrap items-center gap-1 mono text-[10px] uppercase text-muted-foreground">
          {(data.breadcrumb || []).map((crumb, i) => (
            <React.Fragment key={`${crumb}-${i}`}>
              {i > 0 && <ChevronRight size={10} />}
              <span className={i === (data.breadcrumb || []).length - 1 ? "text-foreground" : ""}>{crumb}</span>
            </React.Fragment>
          ))}
        </div>
        <SectionHeader
          eyebrow={data.section_label}
          title={data.title}
          right={
            <span className="mono text-[11px] uppercase text-muted-foreground">
              {data.total} records
            </span>
          }
        />
      </div>

      <Card className="p-5 space-y-4 border-l-4 border-l-primary">
        <CardHeader eyebrow="What this means" title="Explanation" />
        <p className="text-sm text-foreground leading-relaxed">{data.explanation}</p>
        {data.summary && (
          <div className="border border-border bg-secondary/40 px-3 py-2 text-sm text-foreground/90">
            <span className="mono text-[10px] uppercase text-muted-foreground mr-2">Summary</span>
            {data.summary}
          </div>
        )}
        <div className="flex flex-wrap gap-2">
          {data.metric != null && (
            <span className="mono text-[11px] px-2 py-1 bg-secondary border border-border">
              Metric · {data.metric}
            </span>
          )}
          {data.control_id && (
            <span className="mono text-[11px] px-2 py-1 bg-secondary border border-border">
              Control · {data.control_id}
              {data.control_group ? ` · ${data.control_group}` : ""}
            </span>
          )}
          {data.list_href && (
            <Link
              to={data.list_href}
              className="mono text-[11px] uppercase px-2 py-1 border border-primary text-primary hover:bg-primary/5"
            >
              Open filtered register →
            </Link>
          )}
        </div>
        <p className="mono text-[10px] uppercase text-muted-foreground">{data.deepest_hint}</p>
      </Card>

      <Card className="p-5">
        <CardHeader
          eyebrow="Deepest level"
          title={
            data.row_kind === "exceptions"
              ? "Exceptions"
              : data.row_kind === "tasks"
                ? "Tasks"
                : "Parties"
          }
        />
        <DataTable
          testidPrefix="insight-drill"
          rows={data.rows || []}
          searchKeys={
            data.row_kind === "tasks"
              ? ["id", "title", "department", "current_owner"]
              : data.row_kind === "exceptions"
                ? ["id", "party", "control_title", "control_id"]
                : ["party", "entity_name", "reason", "ia_remark"]
          }
          columns={columns}
          onRowClick={(r) => r.href && nav(r.href)}
          initialSort={
            data.row_kind === "tasks"
              ? { key: "sla_consumed_pct", dir: "desc" }
              : { key: "net_after_provision", dir: "desc" }
          }
        />
      </Card>
    </div>
  );
}
