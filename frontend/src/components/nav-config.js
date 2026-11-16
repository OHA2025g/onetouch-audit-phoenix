// Sidebar navigation - filtered by post-login workspace
import {
  Crown, Gavel, Briefcase, FileText, ShieldAlert, ListTree, Beaker,
  TrendingDown, Building2, Users, Wallet, Layers, ScrollText, BookOpen,
  ClipboardList, Bell, CheckCircle2, AlertTriangle, FileWarning,
  PackageOpen, Bot, Network, Sparkles, Flame, BadgeCheck, Inbox,
  Send, ListChecks, Hourglass, ShieldCheck, FileCheck2, FolderArchive, Database,
  GitBranch, Timer, Megaphone, Activity, Upload, Wrench, LayoutDashboard, FileSearch,
  BarChart3, Presentation, History, Shield,
} from "lucide-react";

/** @typedef {"workflow" | "reporting" | "data" | "operations"} WorkspaceId */

export const WORKSPACE_IDS = /** @type {const} */ (["workflow", "reporting", "data", "operations"]);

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
  data: {
    id: "data",
    label: "Data Upload & Agentic Mapping",
    home: "/data",
  },
  operations: {
    id: "operations",
    label: "Operational Work",
    home: "/operations",
  },
};

const ALL = ["workflow", "reporting", "data", "operations"];
const WF_REP = ["workflow", "reporting"];
const OPS = ["operations"];
const DATA = ["data"];

/**
 * Full nav tree. Each item declares which workspace(s) it belongs to.
 */
export const NAV = [
  {
    section: "Executive",
    items: [
      { id: "workflow", label: "Workflow Automation", icon: GitBranch, path: "/workflow", workspaces: ["workflow"] },
      { id: "agents", label: "Agent Workbench", icon: Bot, path: "/agents", workspaces: ["workflow"] },
      { id: "cfo-cockpit", label: "CFO Command Center", icon: Crown, path: "/cfo", workspaces: ["reporting"] },
      { id: "atr-tracker", label: "ATR Tracker", icon: ListChecks, path: "/reporting/atr", workspaces: ["reporting"] },
      { id: "unique-observations", label: "Unique Observations", icon: FileCheck2, path: "/reporting/unique-observations", workspaces: ["reporting"] },
      { id: "unique-analytics", label: "Unique Analytics", icon: BarChart3, path: "/reporting/unique-analytics", workspaces: ["reporting"] },
      { id: "presentations", label: "Presentation Composer", icon: Presentation, path: "/reporting/presentations", workspaces: ["reporting"] },
      { id: "analytical-datasets", label: "Analytical Datasets", icon: Database, path: "/reporting/datasets", workspaces: ["reporting"] },
      { id: "audit-committee", label: "Audit Committee Pack", icon: BadgeCheck, path: "/audit-committee", workspaces: ["reporting"] },
      { id: "ai-narrative", label: "AI Narrative", icon: Sparkles, path: "/ai-narrative", workspaces: ["reporting"] },
      { id: "risk-heatmap", label: "Risk Heatmap", icon: Flame, path: "/risk-heatmap", workspaces: ["reporting"] },
      { id: "data-hub", label: "Data Mapping Hub", icon: Upload, path: "/data", workspaces: DATA },
    ],
  },
  {
    section: "Audit pipeline",
    items: [
      { id: "operations-hub", label: "Operations Hub", icon: Wrench, path: "/operations", workspaces: OPS },
      { id: "prior-audits", label: "Step 0 · Prior Years", icon: History, path: "/operations/prior-audits", workspaces: OPS },
      { id: "ia-scope", label: "IA Scope Pack", icon: BookOpen, path: "/operations/ia-scope", workspaces: OPS },
      { id: "audit-observations", label: "Audit Observations", icon: FileSearch, path: "/operations/audit-observations", workspaces: OPS },
      { id: "risk-rating-calc", label: "Risk Rating Calculation", icon: Shield, path: "/operations/risk-rating", workspaces: OPS },
      { id: "new-audit-report", label: "New Audit Report", icon: FileText, path: "/operations/new-audit-report", workspaces: OPS },
      { id: "edit-audit-report", label: "Edit Audit Report", icon: FileSearch, path: "/operations/edit-audit-report", workspaces: OPS },
    ],
  },
  {
    section: "Receivables Assurance",
    items: [
      { id: "ageing-tower", label: "Ageing Control Tower", icon: ListTree, path: "/ageing", workspaces: [...WF_REP, ...DATA] },
      { id: "entity-exposure", label: "Entity Exposure", icon: Building2, path: "/entities", workspaces: [...WF_REP, ...DATA] },
      { id: "party-register", label: "Party-wise Register", icon: Users, path: "/parties", workspaces: [...WF_REP, ...DATA] },
      { id: "net-exposure", label: "Net Exposure Analysis", icon: TrendingDown, path: "/net-exposure", workspaces: WF_REP },
      { id: "security-deposit", label: "Security Deposit Review", icon: Wallet, path: "/security-deposit", workspaces: WF_REP },
      { id: "prepayment", label: "Prepayment Review", icon: Layers, path: "/prepayment", workspaces: WF_REP },
      { id: "provision", label: "Provision Adequacy", icon: ScrollText, path: "/provision", workspaces: WF_REP },
      { id: "forecast", label: "Cash Recovery Forecast", icon: TrendingDown, path: "/forecast", workspaces: WF_REP },
      { id: "recon", label: "Payment Recon", icon: Activity, path: "/recon", workspaces: [...WF_REP, ...DATA] },
      { id: "invoices", label: "Invoice Extract", icon: FileText, path: "/invoices", workspaces: [...WF_REP, ...DATA] },
      { id: "disputes", label: "Disputes & Waivers", icon: FileWarning, path: "/disputes", workspaces: [...WF_REP, ...OPS] },
      { id: "litigation-cases", label: "Litigation Cases", icon: Gavel, path: "/litigation/cases", workspaces: [...WF_REP, ...OPS] },
      { id: "exits", label: "Exit / F&F Cases", icon: Briefcase, path: "/exits", workspaces: [...WF_REP, ...OPS] },
    ],
  },
  {
    section: "Controls",
    items: [
      { id: "dq-exceptions", label: "DQ Exceptions", icon: ShieldCheck, path: "/dq/exceptions", workspaces: [...WF_REP, ...DATA] },
      { id: "control-library", label: "Control Library", icon: BookOpen, path: "/controls/library", workspaces: WF_REP },
      { id: "control-runs", label: "Control Runs", icon: Beaker, path: "/controls/runs", workspaces: WF_REP },
      { id: "failed-controls", label: "Failed Controls", icon: AlertTriangle, path: "/controls/failed", workspaces: [...WF_REP, ...OPS] },
      { id: "exceptions", label: "Exceptions", icon: ShieldAlert, path: "/exceptions", workspaces: [...WF_REP, ...OPS] },
      { id: "repeat-findings", label: "Repeat Findings", icon: FileWarning, path: "/repeat-findings", workspaces: [...WF_REP, ...OPS] },
    ],
  },
  {
    section: "Action Command Center",
    items: [
      { id: "task-dashboard", label: "Task Management", icon: ClipboardList, path: "/tasks/dashboard", workspaces: [...WF_REP, ...OPS] },
      { id: "collection-queues", label: "Collection Queues", icon: ListChecks, path: "/collections/queues", workspaces: [...WF_REP, ...OPS] },
      { id: "nba-queue", label: "NBA Recommendations", icon: Sparkles, path: "/collections/nba", workspaces: [...WF_REP, ...OPS] },
      { id: "promises", label: "Promise-to-Pay", icon: Hourglass, path: "/collections/promises", workspaces: [...WF_REP, ...OPS] },
      { id: "comms", label: "Comms & Dunning", icon: Megaphone, path: "/collections/comms", workspaces: [...WF_REP, ...OPS] },
      { id: "my-tasks", label: "My Tasks", icon: ClipboardList, path: "/tasks/my", workspaces: [...WF_REP, ...OPS] },
      { id: "assigned-by-me", label: "Assigned by Me", icon: Send, path: "/tasks/assigned-by-me", workspaces: [...WF_REP, ...OPS] },
      { id: "dept-tasks", label: "Department Tasks", icon: Layers, path: "/tasks/department", workspaces: [...WF_REP, ...OPS] },
      { id: "team-tasks", label: "Team Tasks", icon: Users, path: "/tasks/team", workspaces: [...WF_REP, ...OPS] },
      { id: "delegate-board", label: "Delegate Board", icon: Network, path: "/tasks/delegate-board", workspaces: [...WF_REP, ...OPS] },
      { id: "sla-tracker", label: "SLA Tracker", icon: Timer, path: "/sla", workspaces: [...WF_REP, ...OPS] },
      { id: "escalation", label: "Escalation Center", icon: Megaphone, path: "/escalation", workspaces: [...WF_REP, ...OPS] },
      { id: "approvals", label: "Approval Queue", icon: CheckCircle2, path: "/approvals", workspaces: [...WF_REP, ...OPS] },
      { id: "overdue", label: "Overdue Tasks", icon: Hourglass, path: "/tasks/overdue", workspaces: [...WF_REP, ...OPS] },
      { id: "closed", label: "Closed Tasks", icon: BadgeCheck, path: "/tasks/closed", workspaces: [...WF_REP, ...OPS] },
    ],
  },
  {
    section: "Evidence",
    items: [
      { id: "reason-review", label: "Reason Review", icon: FileCheck2, path: "/reasons", workspaces: [...WF_REP, ...OPS, ...DATA] },
      { id: "evidence-hub", label: "Evidence Hub", icon: FolderArchive, path: "/evidence", workspaces: [...WF_REP, ...OPS] },
      { id: "evidence-requests", label: "Evidence Requests", icon: Inbox, path: "/evidence/requests", workspaces: [...WF_REP, ...OPS] },
      { id: "evidence-review", label: "Evidence Review", icon: FileCheck2, path: "/evidence/review", workspaces: [...WF_REP, ...OPS] },
      { id: "ai-evidence", label: "AI Evidence Validation", icon: Bot, path: "/evidence/ai", workspaces: [...WF_REP, ...OPS] },
      { id: "audit-pack", label: "Audit Evidence Pack", icon: PackageOpen, path: "/evidence/pack", workspaces: [...WF_REP, ...OPS] },
    ],
  },
  {
    section: "Data",
    items: [
      {
        id: "ia-scope-data-requirement",
        label: "IA Scope Data Requirement",
        icon: LayoutDashboard,
        path: "/reporting/ia-scope-data-requirement",
        workspaces: ["reporting"],
      },
    ],
  },
  {
    section: "Configuration",
    items: [
      { id: "entity-master", label: "Entity Master", icon: Database, path: "/config/entities", workspaces: [...WF_REP, ...DATA] },
      { id: "entity-unit-map", label: "Entity ↔ Unit Map", icon: GitBranch, path: "/config/entity-unit-map", workspaces: [...WF_REP, ...DATA] },
      { id: "data-ingestion", label: "Excel Data Ingestion", icon: FileText, path: "/config/data-ingestion", workspaces: ["workflow", ...DATA] },
      { id: "party-master", label: "Party Master", icon: Users, path: "/config/parties", workspaces: [...WF_REP, ...DATA] },
      { id: "hierarchy", label: "User Hierarchy", icon: GitBranch, path: "/config/hierarchy", workspaces: ["workflow", ...OPS] },
      { id: "sla-rules", label: "SLA Rules", icon: Timer, path: "/config/sla-rules", workspaces: ["workflow", ...OPS] },
      { id: "escalation-matrix", label: "Escalation Matrix", icon: Megaphone, path: "/config/escalation-matrix", workspaces: ["workflow", ...OPS] },
      { id: "risk-rules", label: "Risk Scoring Rules", icon: Activity, path: "/config/risk-rules", workspaces: WF_REP },
      { id: "notifications-settings", label: "Notification Settings", icon: Bell, path: "/config/notifications", workspaces: ALL },
      { id: "audit-trail", label: "Audit Trail", icon: ScrollText, path: "/audit-trail", workspaces: ALL },
    ],
  },
];

export const FLAT_NAV = NAV.flatMap((s) => s.items.map((i) => ({ ...i, section: s.section })));

/**
 * Path → workspace hints for exclusive homes only.
 * Shared section routes intentionally omit hints so the stored workspace is preserved.
 */
const PATH_WORKSPACE_HINTS = [
  { prefix: "/workflow", workspace: "workflow" },
  { prefix: "/agents", workspace: "workflow" },
  { prefix: "/data", workspace: "data" },
  { prefix: "/operations", workspace: "operations" },
  { prefix: "/cfo", workspace: "reporting" },
  { prefix: "/kpi", workspace: "reporting" },
  { prefix: "/audit-committee", workspace: "reporting" },
  { prefix: "/ai-narrative", workspace: "reporting" },
  { prefix: "/risk-heatmap", workspace: "reporting" },
  { prefix: "/reporting", workspace: "reporting" },
];

export function isWorkspaceId(id) {
  return WORKSPACE_IDS.includes(id);
}

export function inferWorkspaceFromPath(pathname) {
  const path = pathname || "";
  for (const hint of PATH_WORKSPACE_HINTS) {
    if (path === hint.prefix || path.startsWith(`${hint.prefix}/`) || path.startsWith(`${hint.prefix}?`)) {
      return hint.workspace;
    }
  }
  return null;
}

export function getStoredWorkspace() {
  try {
    const v = localStorage.getItem("ota_workspace");
    if (isWorkspaceId(v)) return v;
  } catch {
    /* ignore */
  }
  return null;
}

export function setStoredWorkspace(id) {
  try {
    if (isWorkspaceId(id)) {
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
  const ws = isWorkspaceId(workspaceId) ? workspaceId : "workflow";
  return NAV.map((sec) => ({
    ...sec,
    items: sec.items.filter((it) => (it.workspaces || ALL).includes(ws)),
  })).filter((sec) => sec.items.length > 0);
}
