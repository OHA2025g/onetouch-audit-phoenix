import React from "react";
import { Link } from "react-router-dom";
import { Card, SectionHeader, SecondaryButton, PrimaryButton } from "@/components/Atoms";
import {
  ClipboardList, ListChecks, Sparkles, Hourglass, Megaphone, Timer, CheckCircle2,
  ShieldAlert, FolderArchive, ArrowRight, Inbox, BadgeCheck, BookOpen, FileSearch, FileText,
} from "lucide-react";

const LINKS = [
  {
    title: "IA Scope Pack",
    blurb: "Upload Sample-2 style IA Scope workbooks, map sheets, preview/edit, and maintain the live versioned pack.",
    to: "/operations/ia-scope",
    icon: BookOpen,
    cta: "Open IA Scope →",
    primary: true,
  },
  {
    title: "Audit Observation Management",
    blurb: "Upload Sample-5 Internal Audit reports, verify Background / Observation / Root Cause / Implication / Recommendation, edit with version history, and download.",
    to: "/operations/audit-observations",
    icon: FileSearch,
    cta: "Open audit observations →",
    primary: true,
  },
  {
    title: "Create New Audit Report",
    blurb: "Create a new Internal Audit report workspace — start with New Observation (auditor → management → final save into a report library).",
    to: "/operations/new-audit-report",
    icon: FileText,
    cta: "Create new audit report →",
    primary: true,
  },
  {
    title: "Task Management",
    blurb: "Portfolio view of open work, SLA risk, escalations, and evidence gaps.",
    to: "/tasks/dashboard",
    icon: ClipboardList,
    cta: "Open task dashboard →",
  },
  {
    title: "My Tasks",
    blurb: "Work assigned to you — start here for day-to-day remediation.",
    to: "/tasks/my",
    icon: ClipboardList,
    cta: "My tasks →",
  },
  {
    title: "Collection Queues",
    blurb: "Ranked recovery queue for daily / weekly collector focus.",
    to: "/collections/queues",
    icon: ListChecks,
    cta: "Collection queues →",
  },
  {
    title: "NBA Recommendations",
    blurb: "Next-best-action proposals with HITL execute.",
    to: "/collections/nba",
    icon: Sparkles,
    cta: "NBA queue →",
  },
  {
    title: "Promise-to-Pay",
    blurb: "Track PTP commitments and broken promises.",
    to: "/collections/promises",
    icon: Hourglass,
    cta: "Promises →",
  },
  {
    title: "SLA Tracker",
    blurb: "On-track through Critical bands plus escalation ladder.",
    to: "/sla",
    icon: Timer,
    cta: "SLA tracker →",
  },
  {
    title: "Escalation Center",
    blurb: "Cases at L1–L5 requiring management attention.",
    to: "/escalation",
    icon: Megaphone,
    cta: "Escalations →",
  },
  {
    title: "Approval Queue",
    blurb: "HITL approvals for agent actions and tasks in review.",
    to: "/approvals",
    icon: CheckCircle2,
    cta: "Approvals →",
  },
  {
    title: "Exceptions",
    blurb: "Open control failures waiting for ownership and remediation.",
    to: "/exceptions",
    icon: ShieldAlert,
    cta: "Exceptions →",
  },
  {
    title: "Evidence Requests",
    blurb: "Chase list for open tasks still missing uploads.",
    to: "/evidence/requests",
    icon: Inbox,
    cta: "Evidence requests →",
  },
  {
    title: "Evidence Hub",
    blurb: "Sufficiency scores across the open task population.",
    to: "/evidence",
    icon: FolderArchive,
    cta: "Evidence hub →",
  },
  {
    title: "Overdue Tasks",
    blurb: "SLA-breached work that needs immediate clearance.",
    to: "/tasks/overdue",
    icon: BadgeCheck,
    cta: "Overdue →",
  },
];

export default function OperationsHub() {
  return (
    <div data-testid="operations-hub" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Operational Work"
        title="Tasks · Collections · SLA"
        right={
          <div className="flex flex-wrap gap-2">
            <PrimaryButton as={Link} to="/operations/ia-scope" data-testid="ops-hub-cta-ia-scope">
              <BookOpen size={12} /> Open IA Scope Pack
            </PrimaryButton>
            <SecondaryButton as={Link} to="/operations/audit-observations" data-testid="ops-hub-cta-aor">
              <FileSearch size={12} /> Audit Observations
            </SecondaryButton>
            <SecondaryButton as={Link} to="/operations/new-audit-report" data-testid="ops-hub-cta-new-report">
              <FileText size={12} /> New Audit Report
            </SecondaryButton>
          </div>
        }
      />
      <p className="text-sm text-muted-foreground max-w-3xl leading-relaxed">
        Day-to-day execution workspace for collectors, delegates, and team leads — own exceptions,
        clear SLA risk, run collection queues, and close evidence gaps.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <Card
              key={item.to}
              className={`p-5 border-t-[3px] ${item.primary ? "border-t-warn" : "border-t-border"}`}
              data-testid={`ops-hub-card-${item.to.replace(/\//g, "-")}`}
            >
              <div className="flex items-start gap-3 mb-3">
                <span className="w-10 h-10 border border-border flex items-center justify-center text-warn shrink-0">
                  <Icon size={18} strokeWidth={1.75} />
                </span>
                <div>
                  <div className="font-medium text-ink">{item.title}</div>
                  <p className="text-sm text-muted-foreground mt-1 leading-relaxed">{item.blurb}</p>
                </div>
              </div>
              <SecondaryButton as={Link} to={item.to} className="w-full justify-between">
                {item.cta} <ArrowRight size={12} />
              </SecondaryButton>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
