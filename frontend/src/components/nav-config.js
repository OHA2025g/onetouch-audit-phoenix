// Sidebar navigation - filtered by post-login workspace (workflow | reporting)
import {
  Crown, Gavel, Briefcase, FileText, ShieldAlert, ListTree, Beaker,
  TrendingDown, Building2, Users, Wallet, Layers, ScrollText, BookOpen,
  ClipboardList, Bell, CheckCircle2, AlertTriangle, FileWarning,
  PackageOpen, Bot, Network, Sparkles, Flame, BadgeCheck, Inbox,
  Send, ListChecks, Hourglass, ShieldCheck, FileCheck2, FolderArchive, Database,
  GitBranch, Timer, Megaphone, Activity
} from "lucide-react";

/** @typedef {"workflow" | "reporting"} WorkspaceId */

export const WORKSPACE_META = {
  workflow: {
    id: "workflow",
    label: "Agentic Workflow Automation",
    home: "/workflow",
  },
  reporting: {
    id: "reporting",
    label: "Agentic AI Reporting",
    home: "/cfo",
  },
};

/**
 * Full nav tree. Each item declares which workspace(s) it belongs to.
 * Shared config (masters, audit trail) appears in both.
 */
export const NAV = [
  {
    section: "Executive",
    items: [
      { id: "workflow", label: "Workflow Automation", icon: GitBranch, path: "/workflow", workspaces: ["workflow"] },
      { id: "cfo-cockpit", label: "CFO Command Center", icon: Crown, path: "/cfo", workspaces: ["reporting"] },
      { id: "audit-committee", label: "Audit Committee Pack", icon: BadgeCheck, path: "/audit-committee", workspaces: ["reporting"] },
      { id: "ai-narrative", label: "AI Narrative", icon: Sparkles, path: "/ai-narrative", workspaces: ["reporting"] },
      { id: "agents", label: "Agent Workbench", icon: Bot, path: "/agents", workspaces: ["workflow"] },
      { id: "risk-heatmap", label: "Risk Heatmap", icon: Flame, path: "/risk-heatmap", workspaces: ["reporting"] },
    ],
  },
  {
    section: "Receivables Assurance",
    items: [
      { id: "ageing-tower", label: "Ageing Control Tower", icon: ListTree, path: "/ageing", workspaces: ["reporting"] },
      { id: "entity-exposure", label: "Entity Exposure", icon: Building2, path: "/entities", workspaces: ["reporting"] },
      { id: "party-register", label: "Party-wise Register", icon: Users, path: "/parties", workspaces: ["reporting"] },
      { id: "net-exposure", label: "Net Exposure Analysis", icon: TrendingDown, path: "/net-exposure", workspaces: ["reporting"] },
      { id: "security-deposit", label: "Security Deposit Review", icon: Wallet, path: "/security-deposit", workspaces: ["workflow"] },
      { id: "prepayment", label: "Prepayment Review", icon: Layers, path: "/prepayment", workspaces: ["reporting"] },
      { id: "provision", label: "Provision Adequacy", icon: ScrollText, path: "/provision", workspaces: ["workflow", "reporting"] },
      { id: "forecast", label: "Cash Recovery Forecast", icon: TrendingDown, path: "/forecast", workspaces: ["workflow", "reporting"] },
      { id: "recon", label: "Payment Recon", icon: Activity, path: "/recon", workspaces: ["workflow"] },
      { id: "invoices", label: "Invoice Extract", icon: FileText, path: "/invoices", workspaces: ["workflow"] },
      { id: "disputes", label: "Disputes & Waivers", icon: FileWarning, path: "/disputes", workspaces: ["workflow"] },
      { id: "litigation-cases", label: "Litigation Cases", icon: Gavel, path: "/litigation/cases", workspaces: ["workflow"] },
      { id: "exits", label: "Exit / F&F Cases", icon: Briefcase, path: "/exits", workspaces: ["workflow"] },
    ],
  },
  {
    section: "Controls",
    items: [
      { id: "dq-exceptions", label: "DQ Exceptions", icon: ShieldCheck, path: "/dq/exceptions", workspaces: ["workflow"] },
      { id: "control-library", label: "Control Library", icon: BookOpen, path: "/controls/library", workspaces: ["workflow"] },
      { id: "control-runs", label: "Control Runs", icon: Beaker, path: "/controls/runs", workspaces: ["workflow"] },
      { id: "failed-controls", label: "Failed Controls", icon: AlertTriangle, path: "/controls/failed", workspaces: ["workflow"] },
      { id: "exceptions", label: "Exceptions", icon: ShieldAlert, path: "/exceptions", workspaces: ["workflow"] },
      { id: "repeat-findings", label: "Repeat Findings", icon: FileWarning, path: "/repeat-findings", workspaces: ["workflow"] },
    ],
  },
  {
    section: "Action Command Center",
    items: [
      { id: "collection-queues", label: "Collection Queues", icon: ListChecks, path: "/collections/queues", workspaces: ["workflow"] },
      { id: "nba-queue", label: "NBA Recommendations", icon: Sparkles, path: "/collections/nba", workspaces: ["workflow"] },
      { id: "promises", label: "Promise-to-Pay", icon: Hourglass, path: "/collections/promises", workspaces: ["workflow"] },
      { id: "comms", label: "Comms & Dunning", icon: Megaphone, path: "/collections/comms", workspaces: ["workflow"] },
      { id: "my-tasks", label: "My Tasks", icon: ClipboardList, path: "/tasks/my", workspaces: ["workflow"] },
      { id: "assigned-by-me", label: "Assigned by Me", icon: Send, path: "/tasks/assigned-by-me", workspaces: ["workflow"] },
      { id: "dept-tasks", label: "Department Tasks", icon: Layers, path: "/tasks/department", workspaces: ["workflow"] },
      { id: "team-tasks", label: "Team Tasks", icon: Users, path: "/tasks/team", workspaces: ["workflow"] },
      { id: "delegate-board", label: "Delegate Board", icon: Network, path: "/tasks/delegate-board", workspaces: ["workflow"] },
      { id: "sla-tracker", label: "SLA Tracker", icon: Timer, path: "/sla", workspaces: ["workflow"] },
      { id: "escalation", label: "Escalation Center", icon: Megaphone, path: "/escalation", workspaces: ["workflow"] },
      { id: "approvals", label: "Approval Queue", icon: CheckCircle2, path: "/approvals", workspaces: ["workflow"] },
      { id: "overdue", label: "Overdue Tasks", icon: Hourglass, path: "/tasks/overdue", workspaces: ["workflow"] },
      { id: "closed", label: "Closed Tasks", icon: BadgeCheck, path: "/tasks/closed", workspaces: ["workflow"] },
    ],
  },
  {
    section: "Evidence",
    items: [
      { id: "reason-review", label: "Reason Review", icon: FileCheck2, path: "/reasons", workspaces: ["workflow"] },
      { id: "evidence-hub", label: "Evidence Hub", icon: FolderArchive, path: "/evidence", workspaces: ["workflow"] },
      { id: "evidence-requests", label: "Evidence Requests", icon: Inbox, path: "/evidence/requests", workspaces: ["workflow"] },
      { id: "evidence-review", label: "Evidence Review", icon: FileCheck2, path: "/evidence/review", workspaces: ["workflow"] },
      { id: "ai-evidence", label: "AI Evidence Validation", icon: Bot, path: "/evidence/ai", workspaces: ["workflow"] },
      { id: "audit-pack", label: "Audit Evidence Pack", icon: PackageOpen, path: "/evidence/pack", workspaces: ["workflow", "reporting"] },
    ],
  },
  {
    section: "Configuration",
    items: [
      { id: "entity-master", label: "Entity Master", icon: Database, path: "/config/entities", workspaces: ["workflow", "reporting"] },
      { id: "data-ingestion", label: "Excel Data Ingestion", icon: FileText, path: "/config/data-ingestion", workspaces: ["workflow"] },
      { id: "party-master", label: "Party Master", icon: Users, path: "/config/parties", workspaces: ["workflow", "reporting"] },
      { id: "hierarchy", label: "User Hierarchy", icon: GitBranch, path: "/config/hierarchy", workspaces: ["workflow"] },
      { id: "sla-rules", label: "SLA Rules", icon: Timer, path: "/config/sla-rules", workspaces: ["workflow"] },
      { id: "escalation-matrix", label: "Escalation Matrix", icon: Megaphone, path: "/config/escalation-matrix", workspaces: ["workflow"] },
      { id: "risk-rules", label: "Risk Scoring Rules", icon: Activity, path: "/config/risk-rules", workspaces: ["workflow", "reporting"] },
      { id: "notifications-settings", label: "Notification Settings", icon: Bell, path: "/config/notifications", workspaces: ["workflow", "reporting"] },
      { id: "audit-trail", label: "Audit Trail", icon: ScrollText, path: "/audit-trail", workspaces: ["workflow", "reporting"] },
    ],
  },
];

export const FLAT_NAV = NAV.flatMap((s) => s.items.map((i) => ({ ...i, section: s.section })));

const PATH_WORKSPACE_HINTS = [
  { prefix: "/workflow", workspace: "workflow" },
  { prefix: "/agents", workspace: "workflow" },
  { prefix: "/dq", workspace: "workflow" },
  { prefix: "/controls", workspace: "workflow" },
  { prefix: "/exceptions", workspace: "workflow" },
  { prefix: "/repeat-findings", workspace: "workflow" },
  { prefix: "/collections", workspace: "workflow" },
  { prefix: "/tasks", workspace: "workflow" },
  { prefix: "/sla", workspace: "workflow" },
  { prefix: "/escalation", workspace: "workflow" },
  { prefix: "/approvals", workspace: "workflow" },
  { prefix: "/reasons", workspace: "workflow" },
  { prefix: "/evidence", workspace: "workflow" },
  { prefix: "/disputes", workspace: "workflow" },
  { prefix: "/litigation", workspace: "workflow" },
  { prefix: "/exits", workspace: "workflow" },
  { prefix: "/fnf", workspace: "workflow" },
  { prefix: "/security-deposit", workspace: "workflow" },
  { prefix: "/recon", workspace: "workflow" },
  { prefix: "/invoices", workspace: "workflow" },
  { prefix: "/config/data-ingestion", workspace: "workflow" },
  { prefix: "/config/hierarchy", workspace: "workflow" },
  { prefix: "/config/sla-rules", workspace: "workflow" },
  { prefix: "/config/escalation-matrix", workspace: "workflow" },
  { prefix: "/cfo", workspace: "reporting" },
  { prefix: "/kpi", workspace: "reporting" },
  { prefix: "/audit-committee", workspace: "reporting" },
  { prefix: "/ai-narrative", workspace: "reporting" },
  { prefix: "/risk-heatmap", workspace: "reporting" },
  { prefix: "/ageing", workspace: "reporting" },
  { prefix: "/entities", workspace: "reporting" },
  { prefix: "/parties", workspace: "reporting" },
  { prefix: "/net-exposure", workspace: "reporting" },
  { prefix: "/prepayment", workspace: "reporting" },
];

export function inferWorkspaceFromPath(pathname) {
  const path = pathname || "";
  for (const hint of PATH_WORKSPACE_HINTS) {
    if (path === hint.prefix || path.startsWith(`${hint.prefix}/`) || path.startsWith(`${hint.prefix}?`)) {
      return hint.workspace;
    }
  }
  // Shared routes (provision, forecast, config masters) - keep stored preference
  return null;
}

export function getStoredWorkspace() {
  try {
    const v = localStorage.getItem("ota_workspace");
    if (v === "workflow" || v === "reporting") return v;
  } catch {
    /* ignore */
  }
  return null;
}

export function setStoredWorkspace(id) {
  try {
    if (id === "workflow" || id === "reporting") {
      localStorage.setItem("ota_workspace", id);
    }
  } catch {
    /* ignore */
  }
}

/** Resolve active workspace: path hint → stored → default workflow */
export function resolveWorkspace(pathname) {
  return inferWorkspaceFromPath(pathname) || getStoredWorkspace() || "workflow";
}

export function navForWorkspace(workspaceId) {
  const ws = workspaceId === "reporting" ? "reporting" : "workflow";
  return NAV.map((sec) => ({
    ...sec,
    items: sec.items.filter((it) => (it.workspaces || ["workflow", "reporting"]).includes(ws)),
  })).filter((sec) => sec.items.length > 0);
}
