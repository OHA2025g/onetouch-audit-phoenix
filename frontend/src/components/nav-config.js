// Sidebar navigation tree — modules organized by section
import {
  Crown, Gavel, Briefcase, FileText, ShieldAlert, ListTree, Beaker,
  TrendingDown, Building2, Users, Wallet, Layers, ScrollText, BookOpen,
  ClipboardList, Bell, CheckCircle2, AlertTriangle, FileWarning,
  PackageOpen, Bot, Network, Sparkles, Flame, BadgeCheck, Inbox,
  Send, ListChecks, Hourglass, ShieldCheck, FileCheck2, FolderArchive, Database,
  GitBranch, Timer, Megaphone, Activity
} from "lucide-react";

export const NAV = [
  {
    section: "Executive",
    items: [
      { id: "workflow", label: "Workflow Automation", icon: GitBranch, path: "/workflow" },
      { id: "cfo-cockpit", label: "CFO Command Center", icon: Crown, path: "/cfo" },
      { id: "audit-committee", label: "Audit Committee Pack", icon: BadgeCheck, path: "/audit-committee" },
      { id: "ai-narrative", label: "AI Narrative", icon: Sparkles, path: "/ai-narrative" },
      { id: "agents", label: "Agent Workbench", icon: Bot, path: "/agents" },
      { id: "risk-heatmap", label: "Risk Heatmap", icon: Flame, path: "/risk-heatmap" },
    ],
  },
  {
    section: "Receivables Assurance",
    items: [
      { id: "ageing-tower", label: "Ageing Control Tower", icon: ListTree, path: "/ageing" },
      { id: "entity-exposure", label: "Entity Exposure", icon: Building2, path: "/entities" },
      { id: "party-register", label: "Party-wise Register", icon: Users, path: "/parties" },
      { id: "net-exposure", label: "Net Exposure Analysis", icon: TrendingDown, path: "/net-exposure" },
      { id: "security-deposit", label: "Security Deposit Review", icon: Wallet, path: "/security-deposit" },
      { id: "prepayment", label: "Prepayment Review", icon: Layers, path: "/prepayment" },
      { id: "provision", label: "Provision Adequacy", icon: ScrollText, path: "/provision" },
      { id: "litigation", label: "Litigation & Dispute Tracker", icon: Gavel, path: "/litigation" },
      { id: "fnf", label: "Brand Exit / F&F Tracker", icon: Briefcase, path: "/fnf" },
    ],
  },
  {
    section: "Controls",
    items: [
      { id: "dq-exceptions", label: "DQ Exceptions", icon: ShieldCheck, path: "/dq/exceptions" },
      { id: "control-library", label: "Control Library", icon: BookOpen, path: "/controls/library" },
      { id: "control-runs", label: "Control Runs", icon: Beaker, path: "/controls/runs" },
      { id: "failed-controls", label: "Failed Controls", icon: AlertTriangle, path: "/controls/failed" },
      { id: "exceptions", label: "Exceptions", icon: ShieldAlert, path: "/exceptions" },
      { id: "repeat-findings", label: "Repeat Findings", icon: FileWarning, path: "/repeat-findings" },
    ],
  },
  {
    section: "Action Command Center",
    items: [
      { id: "collection-queues", label: "Collection Queues", icon: ListChecks, path: "/collections/queues" },
      { id: "nba-queue", label: "NBA Recommendations", icon: Sparkles, path: "/collections/nba" },
      { id: "promises", label: "Promise-to-Pay", icon: Hourglass, path: "/collections/promises" },
      { id: "comms", label: "Comms & Dunning", icon: Megaphone, path: "/collections/comms" },
      { id: "my-tasks", label: "My Tasks", icon: ClipboardList, path: "/tasks/my" },
      { id: "assigned-by-me", label: "Assigned by Me", icon: Send, path: "/tasks/assigned-by-me" },
      { id: "dept-tasks", label: "Department Tasks", icon: Layers, path: "/tasks/department" },
      { id: "team-tasks", label: "Team Tasks", icon: Users, path: "/tasks/team" },
      { id: "delegate-board", label: "Delegate Board", icon: Network, path: "/tasks/delegate-board" },
      { id: "sla-tracker", label: "SLA Tracker", icon: Timer, path: "/sla" },
      { id: "escalation", label: "Escalation Center", icon: Megaphone, path: "/escalation" },
      { id: "approvals", label: "Approval Queue", icon: CheckCircle2, path: "/approvals" },
      { id: "overdue", label: "Overdue Tasks", icon: Hourglass, path: "/tasks/overdue" },
      { id: "closed", label: "Closed Tasks", icon: BadgeCheck, path: "/tasks/closed" },
    ],
  },
  {
    section: "Evidence",
    items: [
      { id: "reason-review", label: "Reason Review", icon: FileCheck2, path: "/reasons" },
      { id: "evidence-hub", label: "Evidence Hub", icon: FolderArchive, path: "/evidence" },
      { id: "evidence-requests", label: "Evidence Requests", icon: Inbox, path: "/evidence/requests" },
      { id: "evidence-review", label: "Evidence Review", icon: FileCheck2, path: "/evidence/review" },
      { id: "ai-evidence", label: "AI Evidence Validation", icon: Bot, path: "/evidence/ai" },
      { id: "audit-pack", label: "Audit Evidence Pack", icon: PackageOpen, path: "/evidence/pack" },
    ],
  },
  {
    section: "Configuration",
    items: [
      { id: "entity-master", label: "Entity Master", icon: Database, path: "/config/entities" },
      { id: "data-ingestion", label: "Excel Data Ingestion", icon: FileText, path: "/config/data-ingestion" },
      { id: "party-master", label: "Party Master", icon: Users, path: "/config/parties" },
      { id: "hierarchy", label: "User Hierarchy", icon: GitBranch, path: "/config/hierarchy" },
      { id: "sla-rules", label: "SLA Rules", icon: Timer, path: "/config/sla-rules" },
      { id: "escalation-matrix", label: "Escalation Matrix", icon: Megaphone, path: "/config/escalation-matrix" },
      { id: "risk-rules", label: "Risk Scoring Rules", icon: Activity, path: "/config/risk-rules" },
      { id: "notifications-settings", label: "Notification Settings", icon: Bell, path: "/config/notifications" },
      { id: "audit-trail", label: "Audit Trail", icon: ScrollText, path: "/audit-trail" },
    ],
  },
];

export const FLAT_NAV = NAV.flatMap((s) => s.items.map((i) => ({ ...i, section: s.section })));
