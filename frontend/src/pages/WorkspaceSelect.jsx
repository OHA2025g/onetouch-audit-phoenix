import React from "react";
import { useNavigate } from "react-router-dom";
import { GitBranch, FileText, Sparkles, Upload, Wrench } from "lucide-react";
import { useAuth } from "../lib/auth";
import { setStoredWorkspace } from "../components/nav-config";

function ReportingIcon({ className, strokeWidth }) {
  return (
    <span className={`relative inline-flex items-center justify-center ${className}`}>
      <FileText className="w-6 h-6" strokeWidth={strokeWidth} />
      <Sparkles className="w-3 h-3 absolute -top-0.5 -right-1" strokeWidth={2} />
    </span>
  );
}

const WORKSPACES = [
  {
    id: "workflow",
    title: "Agentic Workflow Automation",
    description:
      "Automate audit workflows, orchestrate tasks, run controls, collect evidence, and streamline finance operations with intelligent agents.",
    tags: ["Controls", "Evidence", "Remediation"],
    cta: "Open Workflow Automation →",
    path: "/workflow",
    accent: {
      border: "border-t-primary",
      blob: "bg-primary/10",
      iconRing: "border-primary/20 bg-primary/5",
      icon: "text-primary",
      button: "bg-primary text-primary-foreground hover:brightness-110",
    },
    Icon: GitBranch,
  },
  {
    id: "reporting",
    title: "Agentic AI Reporting",
    description:
      "Generate intelligent insights, audit reports, committee packs, executive summaries, and data-driven narratives using AI-powered analysis.",
    tags: ["Narratives", "Dashboards", "Exports"],
    cta: "Open CFO Command Center →",
    path: "/cfo",
    accent: {
      border: "border-t-accent",
      blob: "bg-accent/10",
      iconRing: "border-accent/25 bg-accent/5",
      icon: "text-accent",
      button: "bg-accent text-accent-foreground hover:brightness-110",
    },
    Icon: ReportingIcon,
  },
  {
    id: "data",
    title: "Data Upload & Agentic Mapping",
    description:
      "Upload ageing packs, map Excel columns to the assurance schema, clear DQ findings, and validate entity and party masters before the book goes live.",
    tags: ["Ingestion", "Mapping", "DQ"],
    cta: "Open Data Mapping →",
    path: "/data",
    accent: {
      border: "border-t-info",
      blob: "bg-info/10",
      iconRing: "border-info/25 bg-info/5",
      icon: "text-info",
      button: "bg-info text-white hover:brightness-110",
    },
    Icon: Upload,
  },
  {
    id: "operations",
    title: "Operational Work",
    description:
      "Run day-to-day remediation — own tasks, collection queues, SLAs, escalations, approvals, and evidence chase lists for the live portfolio.",
    tags: ["Tasks", "Collections", "SLA"],
    cta: "Open Operational Work →",
    path: "/operations",
    accent: {
      border: "border-t-warn",
      blob: "bg-warn/10",
      iconRing: "border-warn/25 bg-warn/5",
      icon: "text-warn",
      button: "bg-warn text-white hover:brightness-110",
    },
    Icon: Wrench,
  },
];

function firstName(user) {
  const name = user?.name?.trim();
  if (!name) return "there";
  return name.split(/\s+/)[0];
}

export default function WorkspaceSelect() {
  const { user } = useAuth();
  const nav = useNavigate();

  const openWorkspace = (ws) => {
    setStoredWorkspace(ws.id);
    nav(ws.path);
  };

  return (
    <div
      className="h-[100dvh] max-h-[100dvh] bg-app flex flex-col overflow-hidden"
      data-testid="workspace-select"
    >
      <div className="flex-1 min-h-0 flex flex-col px-5 py-5 md:px-10 md:py-6 lg:px-12">
        <div className="max-w-6xl mx-auto w-full flex-1 min-h-0 flex flex-col fade-up">
          {/* Compact header — keeps vertical room for the 2×2 card grid */}
          <header className="shrink-0 mb-4 md:mb-5">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2 mb-3">
              <div className="font-serif-display text-xl text-ink leading-none">OneTouch</div>
              <div className="inline-flex items-center gap-2 border border-border bg-card/90 px-2.5 py-1">
                <span className="inline-block w-1.5 h-1.5 bg-accent rounded-full pulse-dot" />
                <span className="mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                  Post-login workspace
                </span>
              </div>
            </div>
            <h1 className="font-serif-display text-3xl md:text-[40px] tracking-tight text-ink leading-none">
              Welcome back, {firstName(user)}
            </h1>
            <p className="mt-2 text-muted-foreground text-sm md:text-[15px] leading-snug max-w-2xl">
              Choose the workspace you want to open — automate controls, report to the board, upload
              and map source data, or run day-to-day operational work.
            </p>
          </header>

          {/* Equal-size 2×2 grid fills remaining viewport height */}
          <div className="flex-1 min-h-0 grid grid-cols-1 md:grid-cols-2 grid-rows-4 md:grid-rows-2 gap-4 md:gap-5 overflow-y-auto md:overflow-hidden">
            {WORKSPACES.map((ws) => (
              <WorkspaceCard key={ws.id} workspace={ws} onOpen={() => openWorkspace(ws)} />
            ))}
          </div>
        </div>
      </div>

      <footer className="shrink-0 px-5 md:px-10 lg:px-12 py-2.5 flex items-center justify-between gap-4 border-t border-border/70">
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
          OneTouch Audit AI · Workspace selector
        </span>
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hidden sm:inline">
          No left navigation on this screen
        </span>
      </footer>
    </div>
  );
}

function WorkspaceCard({ workspace, onOpen }) {
  const { title, description, tags, cta, accent, Icon } = workspace;

  return (
    <button
      type="button"
      data-testid={`workspace-card-${workspace.id}`}
      onClick={onOpen}
      className={`group relative text-left bg-card border border-border border-t-[3px] ${accent.border} p-5 md:p-6 overflow-hidden card-lift focus-visible:outline-none h-full min-h-0 flex flex-col`}
    >
      <div
        className={`pointer-events-none absolute -top-8 -right-8 w-32 h-32 rounded-full ${accent.blob}`}
        aria-hidden
      />

      <div className={`relative w-12 h-12 border ${accent.iconRing} flex items-center justify-center mb-4 shrink-0`}>
        <Icon className={`w-6 h-6 ${accent.icon}`} strokeWidth={1.75} />
      </div>

      <h2 className="relative text-lg md:text-xl font-semibold tracking-tight text-ink leading-snug shrink-0">
        {title}
      </h2>

      {/* Fixed description band so all four cards stay the same height */}
      <p className="relative mt-2 text-sm text-muted-foreground leading-relaxed line-clamp-3 min-h-[3.75rem] shrink-0">
        {description}
      </p>

      <div className="relative mt-3 flex flex-wrap gap-2 shrink-0">
        {tags.map((tag) => (
          <span
            key={tag}
            className="mono text-[10px] uppercase tracking-wider text-muted-foreground border border-border px-2 py-1"
          >
            {tag}
          </span>
        ))}
      </div>

      <div className="relative flex-1 min-h-2" aria-hidden />

      <div
        className={`relative mt-3 w-full py-3 px-4 mono text-[12px] tracking-wide transition-all shrink-0 ${accent.button}`}
      >
        {cta}
      </div>
    </button>
  );
}
