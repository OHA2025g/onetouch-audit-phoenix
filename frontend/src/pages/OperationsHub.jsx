import React from "react";
import { Link } from "react-router-dom";
import { SectionHeader, SecondaryButton, PrimaryButton, PageHeader } from "@/components/Atoms";
import { HubCard } from "@/components/kit";
import OpsWorkflowSteps from "@/components/OpsWorkflowSteps";
import {
  ClipboardList, ListChecks, Sparkles, Hourglass, Megaphone, Timer, CheckCircle2,
  ShieldAlert, FolderArchive, Inbox, BadgeCheck, BookOpen, FileSearch, FileText, History, Shield,
} from "lucide-react";

const PIPELINE = [
  {
    title: "Step 0 · Prior years audit data",
    blurb: "Upload and maintain earlier quarter/year Internal Audit reports for trend, risk, and scope planning.",
    to: "/operations/prior-audits",
    icon: History,
    cta: "Open Step 0 →",
  },
  {
    title: "Step 1 · IA Scope Pack",
    blurb: "Upload Sample-2 style IA Scope workbooks, map sheets, preview/edit, and maintain the live versioned pack.",
    to: "/operations/ia-scope",
    icon: BookOpen,
    cta: "Open IA Scope →",
  },
  {
    title: "Audit Observation Management",
    blurb: "Upload Sample-5 reports, verify findings, edit with version history, and download.",
    to: "/operations/audit-observations",
    icon: FileSearch,
    cta: "Open audit observations →",
  },
  {
    title: "Automated Risk Rating Calculation",
    blurb: "Calculate overall audit score and tier for each mall, entity, and business unit.",
    to: "/operations/risk-rating",
    icon: Shield,
    cta: "Open risk rating →",
  },
  {
    title: "Create New Audit Report",
    blurb: "Author sections and observations into a new report library workspace.",
    to: "/operations/new-audit-report",
    icon: FileText,
    cta: "Create new audit report →",
  },
  {
    title: "Edit Audit Report",
    blurb: "Open an existing report and edit Sample-5 sections in place.",
    to: "/operations/edit-audit-report",
    icon: FileSearch,
    cta: "Edit existing report →",
  },
];

const DAY_TO_DAY = [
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
    <div data-testid="operations-hub" className="space-y-8 fade-up">
      <PageHeader
        eyebrow="Operational Work"
        title="Operations Hub"
        subtitle="Audit pipeline first, then day-to-day remediation — tasks, collections, and SLA."
        right={
          <div className="flex flex-wrap gap-2">
            <PrimaryButton as={Link} to="/operations/prior-audits" data-testid="ops-hub-cta-prior">
              <History size={12} /> Step 0 · Prior years
            </PrimaryButton>
            <SecondaryButton as={Link} to="/operations/ia-scope" data-testid="ops-hub-cta-ia-scope">
              <BookOpen size={12} /> IA Scope Pack
            </SecondaryButton>
            <SecondaryButton as={Link} to="/operations/audit-observations" data-testid="ops-hub-cta-aor">
              <FileSearch size={12} /> Audit Observations
            </SecondaryButton>
            <SecondaryButton as={Link} to="/operations/new-audit-report" data-testid="ops-hub-cta-new-report">
              <FileText size={12} /> New Audit Report
            </SecondaryButton>
            <SecondaryButton as={Link} to="/operations/edit-audit-report" data-testid="ops-hub-cta-edit-report">
              <FileSearch size={12} /> Edit Audit Report
            </SecondaryButton>
          </div>
        }
      />

      <OpsWorkflowSteps />

      <section className="space-y-4">
        <SectionHeader
          eyebrow="Audit pipeline"
          title="Internal audit workflow"
          subtitle="Prior years → IA Scope → Observations → Risk rating → Create or edit report."
        />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {PIPELINE.map((item) => (
            <HubCard
              key={item.to}
              {...item}
              primary
              testId={`ops-hub-card-${item.to.replace(/\//g, "-")}`}
            />
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          eyebrow="Day-to-day"
          title="Tasks · Collections · SLA"
          subtitle="Execution surfaces for remediation and recovery work."
        />
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {DAY_TO_DAY.map((item) => (
            <HubCard
              key={item.to}
              {...item}
              testId={`ops-hub-card-${item.to.replace(/\//g, "-")}`}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
