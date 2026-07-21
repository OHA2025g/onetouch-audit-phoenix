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
      border: "border-t-blue-600",
      blob: "bg-blue-100/70",
      iconRing: "border-blue-200 bg-blue-50",
      icon: "text-blue-700",
      button: "bg-blue-50 text-blue-700 hover:bg-blue-100",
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
      border: "border-t-emerald-600",
      blob: "bg-emerald-100/70",
      iconRing: "border-emerald-200 bg-emerald-50",
      icon: "text-emerald-700",
      button: "bg-emerald-50 text-emerald-700 hover:bg-emerald-100",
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
    <div className="min-h-screen bg-grid flex flex-col" data-testid="workspace-select">
      <div className="flex-1 flex flex-col justify-center px-6 py-12 md:px-12 lg:px-16">
        <div className="max-w-5xl mx-auto w-full fade-up">
          <div className="inline-flex items-center gap-2 border border-slate-200 bg-white/80 px-2.5 py-1 mb-6">
            <span className="inline-block w-1.5 h-1.5 bg-emerald-500 rounded-full pulse-dot" />
            <span className="mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              Post-login workspace
            </span>
          </div>

          <h1 className="text-4xl md:text-[44px] font-semibold tracking-tight text-slate-900 leading-tight">
            Welcome back, {firstName(user)}!
          </h1>
          <p className="mt-3 text-slate-600 text-[15px] leading-relaxed max-w-2xl">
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
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-slate-400">
          OneTouch Audit AI · Workspace selector
        </span>
        <span className="mono text-[10px] uppercase tracking-[0.14em] text-slate-400 hidden sm:inline">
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
      className={`group relative text-left bg-white border border-slate-200 border-t-[3px] ${accent.border} p-7 overflow-hidden transition-shadow hover:shadow-md focus-visible:outline-none`}
    >
      <div
        className={`pointer-events-none absolute -top-8 -right-8 w-36 h-36 rounded-full ${accent.blob}`}
        aria-hidden
      />

      <div className={`relative w-14 h-14 rounded-full border ${accent.iconRing} flex items-center justify-center mb-6`}>
        <Icon className={`w-6 h-6 ${accent.icon}`} strokeWidth={1.75} />
      </div>

      <h2 className="relative text-xl font-semibold tracking-tight text-slate-900">{title}</h2>
      <p className="relative mt-3 text-sm text-slate-600 leading-relaxed min-h-[4.5rem]">
        {description}
      </p>

      <div className="relative mt-5 flex flex-wrap gap-2">
        {tags.map((tag) => (
          <span
            key={tag}
            className="mono text-[10px] uppercase tracking-wider text-slate-500 border border-slate-200 px-2 py-1"
          >
            {tag}
          </span>
        ))}
      </div>

      <div
        className={`relative mt-8 w-full py-3 px-4 mono text-[12px] tracking-wide ${accent.button} transition-colors`}
      >
        {cta}
      </div>
    </button>
  );
}
