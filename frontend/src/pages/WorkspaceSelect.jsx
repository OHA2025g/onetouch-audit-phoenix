import React from "react";
import { useNavigate } from "react-router-dom";
import { GitBranch, FileText, Sparkles } from "lucide-react";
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
    <div className="min-h-screen bg-app flex flex-col" data-testid="workspace-select">
      <div className="flex-1 flex flex-col justify-center px-6 py-12 md:px-12 lg:px-16">
        <div className="max-w-5xl mx-auto w-full fade-up">
          <div className="font-serif-display text-xl text-ink mb-6">OneTouch</div>
          <div className="inline-flex items-center gap-2 border border-border bg-card/90 px-2.5 py-1 mb-6">
            <span className="inline-block w-1.5 h-1.5 bg-accent rounded-full pulse-dot" />
            <span className="mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
              Post-login workspace
            </span>
          </div>

          <h1 className="font-serif-display text-4xl md:text-[48px] tracking-tight text-ink leading-tight">
            Welcome back, {firstName(user)}
          </h1>
          <p className="mt-3 text-muted-foreground text-[15px] leading-relaxed max-w-2xl">
            Choose the workspace you want to open. Start with agentic audit execution or move
            directly into AI-generated reporting and board-ready narratives.
          </p>

          <div className="mt-10 grid grid-cols-1 md:grid-cols-2 gap-5">
            {WORKSPACES.map((ws) => (
              <WorkspaceCard key={ws.id} workspace={ws} onOpen={() => openWorkspace(ws)} />
            ))}
          </div>
        </div>
      </div>

      <div className="px-6 md:px-12 lg:px-16 pb-6 flex items-center justify-between gap-4">
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground">
          OneTouch Audit AI · Workspace selector
        </span>
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-muted-foreground hidden sm:inline">
          No left navigation on this screen
        </span>
      </div>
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
      className={`group relative text-left bg-card border border-border border-t-[3px] ${accent.border} p-7 overflow-hidden card-lift focus-visible:outline-none`}
    >
      <div
        className={`pointer-events-none absolute -top-8 -right-8 w-36 h-36 rounded-full ${accent.blob}`}
        aria-hidden
      />

      <div className={`relative w-14 h-14 border ${accent.iconRing} flex items-center justify-center mb-6`}>
        <Icon className={`w-6 h-6 ${accent.icon}`} strokeWidth={1.75} />
      </div>

      <h2 className="relative text-xl font-semibold tracking-tight text-ink">{title}</h2>
      <p className="relative mt-3 text-sm text-muted-foreground leading-relaxed min-h-[4.5rem]">
        {description}
      </p>

      <div className="relative mt-5 flex flex-wrap gap-2">
        {tags.map((tag) => (
          <span
            key={tag}
            className="mono text-[10px] uppercase tracking-wider text-muted-foreground border border-border px-2 py-1"
          >
            {tag}
          </span>
        ))}
      </div>

      <div
        className={`relative mt-8 w-full py-3 px-4 mono text-[12px] tracking-wide transition-all ${accent.button}`}
      >
        {cta}
      </div>
    </button>
  );
}
