import React, { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, CardHeader, SectionHeader, StatusPill, EmptyState } from "@/components/Atoms";
import { Bot, Play, CheckCircle2, XCircle, Target, ListChecks, Flag, Users, Info } from "lucide-react";
import { toast } from "sonner";

/** Fallback copy if catalog API is slow / offline */
const FALLBACK = {
  remediation: {
    id: "remediation",
    label: "Close high-impact tasks today",
    short: "Builds a ranked one-day action pack for overdue / high-exposure work.",
    audience: "Team Leads, Delegates",
    purpose: "Find which open tasks hurt most and what to do next.",
    what_it_does: ["Ranks top tasks", "Flags blockers", "Proposes escalate / evidence actions"],
    you_achieve: "An approvable action pack with audit trail.",
    when_to_use: "Start of day on Escalation / Overdue.",
    read_only: false,
    example_goal: "Build today's top-5 remediation pack",
  },
};

function MetaBlock({ icon: Icon, title, children }) {
  return (
    <div className="border border-border bg-secondary/60/60 px-4 py-3">
      <div className="flex items-center gap-1.5 mono text-[10px] uppercase text-muted-foreground mb-1.5">
        {Icon && <Icon size={11} />}
        {title}
      </div>
      <div className="text-sm text-foreground leading-relaxed">{children}</div>
    </div>
  );
}

function AgentExplainer({ meta }) {
  if (!meta) return null;
  return (
    <Card className="p-5 space-y-4" data-testid="agent-explainer">
      <div>
        <div className="eyebrow">About this agent</div>
        <h2 className="text-xl font-medium tracking-tight mt-1">{meta.label}</h2>
        <p className="text-sm text-muted-foreground mt-1">{meta.short}</p>
        <div className="mt-2 inline-flex items-center gap-1 mono text-[10px] uppercase px-2 py-0.5 border border-border text-muted-foreground">
          {meta.read_only ? "Read-only · no approvals needed" : "May propose write-actions · approval required"}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <MetaBlock icon={Target} title="Purpose - why it exists">
          {meta.purpose}
        </MetaBlock>
        <MetaBlock icon={Flag} title="What you achieve by running it">
          {meta.you_achieve}
        </MetaBlock>
        <MetaBlock icon={ListChecks} title="What it does (steps)">
          <ol className="list-decimal pl-4 space-y-1">
            {(meta.what_it_does || []).map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </MetaBlock>
        <MetaBlock icon={Users} title="Who should use it">
          <div>{meta.audience}</div>
          {meta.when_to_use && <div className="mt-2 text-muted-foreground">When: {meta.when_to_use}</div>}
        </MetaBlock>
      </div>

      {(meta.inputs || meta.outputs) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
          {meta.inputs && (
            <div>
              <div className="mono text-[10px] uppercase text-muted-foreground mb-1">Inputs</div>
              <p className="text-foreground/80">{meta.inputs}</p>
            </div>
          )}
          {meta.outputs && (
            <div>
              <div className="mono text-[10px] uppercase text-muted-foreground mb-1">Outputs</div>
              <p className="text-foreground/80">{meta.outputs}</p>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}

function statusLabel(status) {
  if (status === "awaiting_approval") return "Awaiting your approval";
  if (status === "completed") return "Completed";
  if (status === "failed") return "Failed";
  if (status === "running") return "Running";
  return status;
}

function AgentRunCard({ run, meta, onApprove, onReject, busy }) {
  if (!run) return null;
  const pending = (run.proposed_actions || []).filter((a) => a.status === "pending");
  const label = meta?.label || run.agent;

  return (
    <Card className="p-5 space-y-4" data-testid={`agent-run-${run.id}`}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="eyebrow">Run result · {run.agent}</div>
          <div className="font-medium text-lg">{label}</div>
          <div className="text-sm text-muted-foreground mt-1">{run.goal}</div>
          <div className="mono text-[11px] text-muted-foreground mt-1">{run.id} · {statusLabel(run.status)}</div>
        </div>
        <StatusPill status={run.status === "awaiting_approval" ? "Open" : run.status === "completed" ? "Closed" : "Open"} />
      </div>

      <div className="border border-blue-100 bg-primary/5 px-4 py-3">
        <div className="mono text-[10px] uppercase text-blue-800 mb-1">Outcome summary</div>
        <p className="text-sm text-ink leading-relaxed">{run.brief}</p>
      </div>

      {run.answer && (
        <div>
          <div className="eyebrow mb-1">Answer</div>
          <p className="text-sm text-foreground whitespace-pre-wrap border border-border bg-secondary/50 p-3">{run.answer}</p>
        </div>
      )}

      {run.insights?.length > 0 && (
        <div>
          <div className="eyebrow mb-2">Findings</div>
          <ul className="list-disc pl-4 space-y-1 text-sm text-foreground/80">
            {run.insights.map((i) => (
              <li key={i}>{i}</li>
            ))}
          </ul>
        </div>
      )}

      {run.links?.length > 0 && (
        <div>
          <div className="eyebrow mb-2">Verify on these pages</div>
          <div className="flex flex-wrap gap-2">
            {run.links.map((l) => (
              <Link key={l.path} to={l.path} className="mono text-[10px] uppercase border border-border px-2 py-1 hover:border-primary">
                {l.label} →
              </Link>
            ))}
          </div>
        </div>
      )}

      {run.proposed_actions?.length > 0 && (
        <div>
          <div className="eyebrow mb-1">Proposed actions</div>
          <p className="text-xs text-muted-foreground mb-2">
            These will change tasks/notifications only if you Approve. Reject discards them.
          </p>
          <div className="space-y-2">
            {run.proposed_actions.map((a) => (
              <div key={a.id} className="border border-border px-3 py-2 flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-medium">{a.title}</div>
                  <div className="text-xs text-muted-foreground mt-0.5">{a.description}</div>
                  <div className="mono text-[10px] text-muted-foreground mt-1">
                    {a.status === "pending" ? "Needs approval" : a.status}
                    {a.tool ? ` · ${a.tool}` : ""}
                  </div>
                </div>
                {a.href && (
                  <Link to={a.href} className="mono text-[10px] uppercase text-primary">
                    Open →
                  </Link>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {pending.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-2 border-t border-border">
          <button
            type="button"
            disabled={busy}
            onClick={() => onApprove(run.id)}
            className="mono text-[11px] uppercase bg-emerald-700 text-white px-3 py-2 hover:bg-emerald-800 inline-flex items-center gap-1"
          >
            <CheckCircle2 size={12} /> Approve all ({pending.length})
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => onReject(run.id)}
            className="mono text-[11px] uppercase border border-border px-3 py-2 hover:border-red-600 hover:text-crit inline-flex items-center gap-1"
          >
            <XCircle size={12} /> Reject all
          </button>
        </div>
      )}

      {run.steps?.length > 0 && (
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer mono uppercase">
            How it worked · {run.steps.length} steps · {run.tool_calls?.length || 0} data tools
          </summary>
          <ul className="mt-2 space-y-1 pl-2 border-l border-border">
            {run.steps.map((s, i) => (
              <li key={`${s.at}-${i}`}>
                <span className="uppercase text-muted-foreground">{s.type}</span> - {s.summary}
              </li>
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}

export default function AgentsWorkbench() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [catalog, setCatalog] = useState([]);
  const [howto, setHowto] = useState(null);
  const [runs, setRuns] = useState([]);
  const [active, setActive] = useState(null);
  const [agent, setAgent] = useState(searchParams.get("agent") || "remediation");
  const [question, setQuestion] = useState(searchParams.get("question") || "");
  const [taskId, setTaskId] = useState(searchParams.get("task_id") || "");
  const [sectionFilter, setSectionFilter] = useState(searchParams.get("section") || "");
  const [busy, setBusy] = useState(false);

  const loadRuns = () => api.get("/agents/runs", { params: { limit: 20 } }).then((r) => setRuns(r.data.items || []));

  useEffect(() => {
    api.get("/agents/catalog").then((r) => {
      setCatalog(r.data.agents || []);
      setHowto(r.data.howto || null);
    });
    loadRuns();
  }, []);

  useEffect(() => {
    if (searchParams.get("agent")) setAgent(searchParams.get("agent"));
    if (searchParams.get("section") != null) setSectionFilter(searchParams.get("section") || "");
    const runId = searchParams.get("run");
    if (runId) {
      api.get(`/agents/runs/${runId}`).then((r) => setActive(r.data.run)).catch(() => {});
    }
  }, [searchParams]);

  const filteredCatalog = useMemo(() => {
    if (!sectionFilter) return catalog;
    return catalog.filter((a) => a.section === sectionFilter);
  }, [catalog, sectionFilter]);

  const selected = useMemo(() => {
    const fromApi = catalog.find((a) => a.id === agent);
    return fromApi || FALLBACK[agent] || { id: agent, label: agent, short: "", purpose: "", what_it_does: [], you_achieve: "" };
  }, [catalog, agent]);

  const runAgent = async () => {
    setBusy(true);
    try {
      const params = {};
      if (agent === "portfolio_qa") params.question = question || selected.example_goal || "Summarize portfolio risk and SLA pressure";
      if (agent === "evidence" && taskId) params.task_id = taskId;
      if (agent === "investigate") {
        if (searchParams.get("entity")) params.entity = searchParams.get("entity");
        if (searchParams.get("band")) params.band = searchParams.get("band");
        if (searchParams.get("kpi_key")) params.kpi_key = searchParams.get("kpi_key");
      }
      if (agent === "remediation") params.top_n = 5;
      if (agent === "prioritisation") {
        params.horizon = "daily";
        params.top_n = 15;
      }
      if (agent === "reason_intelligence" && searchParams.get("party_id")) {
        params.party_id = searchParams.get("party_id");
      }

      const goal =
        agent === "portfolio_qa"
          ? params.question
          : agent === "investigate"
            ? `Investigate ${[params.entity, params.band, params.kpi_key].filter(Boolean).join(" · ") || "portfolio"}`
            : selected.example_goal || selected.label;

      const r = await api.post("/agents/run", { agent, goal, params });
      setActive(r.data.run);
      if (r.data.run?.status === "failed" && r.data.run?.error === "preflight_failed") {
        toast.error("Blocked by DQ gate - run Data Quality Gate first");
      } else {
        toast.success(`${selected.label}: run complete`);
      }
      loadRuns();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Agent run failed");
    } finally {
      setBusy(false);
    }
  };

  const onApprove = async (runId) => {
    setBusy(true);
    try {
      const r = await api.post(`/agents/runs/${runId}/approve`, {});
      setActive(r.data.run);
      toast.success("Approved - actions executed");
      loadRuns();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Approve failed");
    } finally {
      setBusy(false);
    }
  };

  const onReject = async (runId) => {
    setBusy(true);
    try {
      const r = await api.post(`/agents/runs/${runId}/reject`, { reason: "Rejected from workbench" });
      setActive(r.data.run);
      toast.message("Actions rejected");
      loadRuns();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Reject failed");
    } finally {
      setBusy(false);
    }
  };

  const selectAgent = (id) => {
    setAgent(id);
    setActive(null);
    const next = new URLSearchParams(searchParams);
    next.set("agent", id);
    setSearchParams(next, { replace: true });
  };

  return (
    <div data-testid="agents-workbench" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Agentic Assurance"
        title="Agent Workbench"
        right={
          <span className="flex items-center gap-3">
            <Link to="/workflow" className="mono text-[11px] uppercase text-primary hover:underline">
              Workflow Automation →
            </Link>
            <span className="mono text-[11px] uppercase text-muted-foreground flex items-center gap-1">
              <Bot size={12} /> Pick → Understand → Run → Approve
            </span>
          </span>
        }
      />

      {howto && (
        <Card className="p-4 flex gap-3 items-start border-border">
          <Info size={16} className="text-muted-foreground mt-0.5 shrink-0" />
          <div>
            <div className="font-medium text-sm mb-1">{howto.title}</div>
            <ol className="list-decimal pl-4 text-sm text-foreground/80 space-y-0.5">
              {(howto.steps || []).map((s) => (
                <li key={s}>{s}</li>
              ))}
            </ol>
            {howto.note && <p className="text-xs text-muted-foreground mt-2">{howto.note}</p>}
          </div>
        </Card>
      )}

      <div className="flex flex-wrap gap-2">
        {[
          { id: "", label: "All" },
          { id: "controls", label: "Controls" },
          { id: "evidence", label: "Evidence" },
          { id: "remediation", label: "Remediation" },
          { id: "reporting", label: "Reporting" },
        ].map((s) => (
          <button
            key={s.id || "all"}
            type="button"
            onClick={() => {
              setSectionFilter(s.id);
              const next = new URLSearchParams(searchParams);
              if (s.id) next.set("section", s.id);
              else next.delete("section");
              setSearchParams(next, { replace: true });
            }}
            className={`mono text-[10px] uppercase px-2.5 py-1 border ${
              sectionFilter === s.id ? "border-primary bg-secondary/60" : "border-border"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Catalog */}
        <Card className="p-4 lg:col-span-4 space-y-3" id="agent-catalog">
          <CardHeader eyebrow="1 · Choose" title="Which job do you need?" />
          <div className="space-y-2 max-h-[70vh] overflow-y-auto pr-1">
            {(filteredCatalog.length ? filteredCatalog : Object.values(FALLBACK)).map((a) => (
              <button
                key={a.id}
                type="button"
                onClick={() => selectAgent(a.id)}
                className={`w-full text-left border px-3 py-2.5 transition-colors ${
                  agent === a.id ? "border-primary bg-secondary/60 shadow-sm" : "border-border hover:border-primary/40"
                }`}
                data-testid={`agent-select-${a.id}`}
              >
                <div className="text-sm font-medium leading-snug">{a.label}</div>
                <div className="text-xs text-muted-foreground mt-1 leading-relaxed">{a.short || a.description}</div>
                <div className="mono text-[9px] uppercase text-muted-foreground mt-1.5">
                  {a.section || "-"} · {a.read_only ? "Read-only" : "Needs approval"} · {a.id}
                </div>
              </button>
            ))}
          </div>
        </Card>

        {/* Explainer + run controls + result */}
        <div className="lg:col-span-8 space-y-4">
          <AgentExplainer meta={selected} />

          <Card className="p-5 space-y-3">
            <CardHeader eyebrow="2 · Configure & run" title="Run when you understand the outcomes above" />

            {agent === "portfolio_qa" && (
              <div>
                <label className="mono text-[10px] uppercase text-muted-foreground">Your question</label>
                <textarea
                  className="mt-1 w-full border border-border p-2 text-sm min-h-[88px]"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="e.g. Which departments have SLA breached tasks?"
                />
              </div>
            )}
            {agent === "evidence" && (
              <div>
                <label className="mono text-[10px] uppercase text-muted-foreground">Task ID (optional - leaves blank to auto-pick pending evidence)</label>
                <input
                  className="mt-1 w-full border border-border p-2 text-sm mono"
                  value={taskId}
                  onChange={(e) => setTaskId(e.target.value)}
                  placeholder="TSK-00001"
                />
              </div>
            )}
            {agent === "investigate" && (
              <div className="text-sm text-muted-foreground border border-dashed border-border px-3 py-2">
                {(searchParams.get("entity") || searchParams.get("band") || searchParams.get("kpi_key")) ? (
                  <>
                    Scoped from drill:{" "}
                    <span className="font-medium">
                      {[searchParams.get("entity"), searchParams.get("band"), searchParams.get("kpi_key")].filter(Boolean).join(" · ")}
                    </span>
                  </>
                ) : (
                  <>
                    Tip: open from a heatmap cell or KPI “Investigate” button for scoped analysis, or run here for a portfolio-wide brief.
                  </>
                )}
              </div>
            )}

            <button
              type="button"
              data-testid="agent-run-btn"
              disabled={busy}
              onClick={runAgent}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-4 py-2.5 hover:bg-primary inline-flex items-center gap-2"
            >
              <Play size={12} /> {busy ? "Running…" : `Run - ${selected.label}`}
            </button>
          </Card>

          {active ? (
            <>
              <div className="eyebrow px-1">3 · Result</div>
              <AgentRunCard
                run={active}
                meta={catalog.find((a) => a.id === active.agent) || selected}
                onApprove={onApprove}
                onReject={onReject}
                busy={busy}
              />
            </>
          ) : (
            <Card className="p-6 text-sm text-muted-foreground border-dashed">
              After you run, the outcome summary, findings, verify-links, and any approval actions appear here.
            </Card>
          )}

          <Card className="p-5">
            <CardHeader eyebrow="History" title="Recent runs" />
            {!runs.length ? (
              <EmptyState
                title="No runs yet"
                hint="Pick an agent from the catalog and click Run to see outcomes here."
                actionLabel="Scroll to catalog ↑"
                action={() => document.getElementById("agent-catalog")?.scrollIntoView({ behavior: "smooth" })}
                className="py-4"
              />
            ) : (
              <div className="divide-y divide-border">
                {runs.map((r) => {
                  const m = catalog.find((a) => a.id === r.agent);
                  return (
                    <button
                      key={r.id}
                      type="button"
                      className="w-full text-left py-2.5 flex items-center justify-between gap-3 hover:bg-secondary/60 px-1"
                      onClick={() => {
                        setActive(r);
                        setAgent(r.agent);
                      }}
                    >
                      <div>
                        <div className="text-sm font-medium">{m?.label || r.agent}</div>
                        <div className="text-xs text-muted-foreground truncate max-w-md">{r.goal}</div>
                        <div className="mono text-[10px] text-muted-foreground">{r.id} · {statusLabel(r.status)}</div>
                      </div>
                      <span className="mono text-[10px] uppercase text-muted-foreground shrink-0">
                        {(r.proposed_actions || []).filter((a) => a.status === "pending").length} to approve
                      </span>
                    </button>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
