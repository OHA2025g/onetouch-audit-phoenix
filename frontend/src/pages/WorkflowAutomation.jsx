import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import { Card, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import { Bot, Play, ShieldCheck, FolderArchive, Megaphone, ArrowRight, AlertTriangle } from "lucide-react";
import { toast } from "sonner";

const SECTION_META = {
  controls: {
    icon: ShieldCheck,
    title: "Controls",
    blurb: "Run control health checks, enforce the data-quality gate, and clean Excel loads before automation continues.",
    accent: "border-t-primary",
  },
  evidence: {
    icon: FolderArchive,
    title: "Evidence",
    blurb: "Score evidence packs and structure outstanding reasons so cases clear with audit-ready proof.",
    accent: "border-t-accent",
  },
  remediation: {
    icon: Megaphone,
    title: "Remediation",
    blurb: "Prioritise collections, close high-impact tasks, watch SLAs, and investigate red portfolio signals.",
    accent: "border-t-warn",
  },
};

export default function WorkflowAutomation() {
  const [agents, setAgents] = useState([]);
  const [sections, setSections] = useState([]);
  const [gate, setGate] = useState(null);
  const [busy, setBusy] = useState(null);
  const nav = useNavigate();

  const load = () => {
    api.get("/agents/catalog").then((r) => {
      setAgents(r.data.agents || []);
      setSections(r.data.sections || []);
    });
    api.get("/dq/gate").then((r) => setGate(r.data.gate)).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const bySection = (id) => agents.filter((a) => a.section === id);

  const runAgent = async (agentId) => {
    setBusy(agentId);
    try {
      const meta = agents.find((a) => a.id === agentId);
      const r = await api.post("/agents/run", {
        agent: agentId,
        goal: meta?.example_goal || meta?.label,
        params: agentId === "prioritisation" ? { horizon: "daily", top_n: 15 } : {},
      });
      const run = r.data.run;
      toast.success(run.status === "failed" ? `Blocked: ${run.brief}` : `${meta?.label || agentId} complete`);
      if (run.id) nav(`/agents?agent=${agentId}&run=${run.id}`);
      else nav(`/agents?agent=${agentId}`);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Agent run failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div data-testid="workflow-automation" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Agentic Workflow Automation"
        title="Controls · Evidence · Remediation"
        right={
          <SecondaryButton as={Link} to="/agents">
            <Bot size={12} /> Full workbench
          </SecondaryButton>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl leading-relaxed">
        Automate audit workflows, orchestrate tasks, run controls, collect evidence, and streamline finance
        operations with intelligent agents. Phase 1 focuses on data quality, priority queues, reason
        classification, and remediation packs - all with human approval on writes.
      </p>

      {gate && (
        <Card className={`p-4 flex flex-wrap items-center justify-between gap-3 border-t-[3px] ${gate.blocked ? "border-t-crit" : "border-t-good"}`}>
          <div className="flex items-start gap-3">
            <AlertTriangle size={18} className={gate.blocked ? "text-crit" : "text-good"} />
            <div>
              <div className="font-medium text-sm text-ink">Data quality gate · {gate.status || "unknown"}</div>
              <div className="text-xs text-muted-foreground mt-0.5">
                Critical {gate.critical ?? 0} · Warn {gate.warn ?? 0} · Info {gate.info ?? 0}
                {gate.blocked ? " - write-agents blocked until criticals clear" : " - automation clear to run"}
              </div>
            </div>
          </div>
          <div className="flex gap-2">
            <SecondaryButton as={Link} to="/dq/exceptions">View exceptions →</SecondaryButton>
            <PrimaryButton type="button" disabled={!!busy} onClick={() => runAgent("dq_gate")}>
              {busy === "dq_gate" ? "Running…" : "Run DQ gate"}
            </PrimaryButton>
          </div>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {(sections.length ? sections : Object.keys(SECTION_META).map((id) => ({ id, ...SECTION_META[id] }))).map((sec) => {
          const meta = SECTION_META[sec.id] || SECTION_META.controls;
          const Icon = meta.icon;
          const list = bySection(sec.id);
          return (
            <Card
              key={sec.id}
              id={sec.id}
              className={`p-5 border-t-[3px] ${meta.accent} space-y-4`}
              data-testid={`workflow-section-${sec.id}`}
            >
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 border border-border bg-secondary/60 flex items-center justify-center">
                  <Icon size={18} className="text-primary" />
                </div>
                <div>
                  <div className="mono text-[10px] uppercase text-muted-foreground">Workflow pillar</div>
                  <h2 className="text-lg font-semibold tracking-tight">{sec.label || meta.title}</h2>
                  <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{sec.description || meta.blurb}</p>
                </div>
              </div>

              <div className="space-y-2">
                {list.map((a) => (
                  <div
                    key={a.id}
                    className="border border-border px-3 py-2.5 hover:border-primary/40 transition-colors"
                    data-testid={`workflow-agent-${a.id}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="text-sm font-medium leading-snug">{a.label}</div>
                        <div className="text-xs text-muted-foreground mt-1 leading-relaxed">{a.short}</div>
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          <span className="mono text-[9px] uppercase text-muted-foreground border border-border px-1.5 py-0.5">
                            {a.read_only ? "Read-only" : "HITL writes"}
                          </span>
                          <span className="mono text-[9px] uppercase text-muted-foreground border border-border px-1.5 py-0.5">
                            Phase {a.phase || 1}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <PrimaryButton type="button" disabled={!!busy} onClick={() => runAgent(a.id)}>
                        <Play size={10} /> {busy === a.id ? "Running…" : "Run"}
                      </PrimaryButton>
                      <SecondaryButton as={Link} to={`/agents?agent=${a.id}&section=${a.section}`}>
                        About <ArrowRight size={10} />
                      </SecondaryButton>
                    </div>
                  </div>
                ))}
                {!list.length && (
                  <div className="text-xs text-muted-foreground py-4 border border-dashed border-border px-3">
                    Loading agents…
                  </div>
                )}
              </div>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <Link to="/dq/exceptions" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 1</div>
          <div className="font-medium">DQ Exceptions register →</div>
        </Link>
        <Link to="/collections/queues" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 1</div>
          <div className="font-medium">Collection priority queues →</div>
        </Link>
        <Link to="/reasons" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 1</div>
          <div className="font-medium">Reason review (HITL) →</div>
        </Link>
        <Link to="/collections/nba" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 2</div>
          <div className="font-medium">NBA recommendations →</div>
        </Link>
        <Link to="/collections/promises" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 2</div>
          <div className="font-medium">Promise-to-pay monitor →</div>
        </Link>
        <Link to="/collections/comms" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 2</div>
          <div className="font-medium">Comms & dunning drafts →</div>
        </Link>
        <Link to="/disputes" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 3</div>
          <div className="font-medium">Disputes & waivers (SoD) →</div>
        </Link>
        <Link to="/exits" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 3</div>
          <div className="font-medium">Exit / F&F cases →</div>
        </Link>
        <Link to="/litigation/cases" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 3</div>
          <div className="font-medium">Litigation cases & hearings →</div>
        </Link>
        <Link to="/security-deposit" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 3</div>
          <div className="font-medium">SD overcoverage HITL adjust →</div>
        </Link>
        <Link to="/provision" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 4</div>
          <div className="font-medium">Provision band recommendations →</div>
        </Link>
        <Link to="/forecast" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Phase 4</div>
          <div className="font-medium">Cash recovery forecast →</div>
        </Link>
        <Link to="/recon" className="border border-border px-4 py-3 hover:border-primary text-sm">
          <div className="mono text-[10px] uppercase text-muted-foreground">Blocked</div>
          <div className="font-medium">Payment recon (ERP pending) →</div>
        </Link>
      </div>
    </div>
  );
}
