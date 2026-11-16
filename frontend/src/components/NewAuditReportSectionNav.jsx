import React from "react";
import { Link, useLocation } from "react-router-dom";
import { SecondaryButton } from "@/components/Atoms";
import {
  CREATE_AUDIT_REPORT_BASE,
  EDIT_AUDIT_REPORT_BASE,
  useReportEditContext,
} from "@/hooks/useReportEditContext";
import {
  Eye,
  BookMarked,
  Shield,
  Users,
  ClipboardList,
  BarChart3,
  PieChart,
  Table2,
  Lightbulb,
  Wallet,
  HandCoins,
  ListChecks,
  FilePlus2,
} from "lucide-react";
import { cn } from "@/lib/utils";

/** All Create New Audit Report section shortcuts (reportId preserved in edit mode). */
export const NEW_AUDIT_REPORT_NAV = [
  { id: "preview", label: "Preview Report", group: "overview", path: "/operations/new-audit-report/preview", icon: Eye, testId: "new-audit-report-cta-preview" },
  { id: "background", label: "Background", group: "setup", path: "/operations/new-audit-report/background", icon: BookMarked, testId: "new-audit-report-cta-bg" },
  { id: "risk-rating", label: "Risk Rating", group: "setup", path: "/operations/new-audit-report/risk-rating", icon: Shield, testId: "new-audit-report-cta-risk" },
  { id: "distribution", label: "Distribution", group: "setup", path: "/operations/new-audit-report/distribution", icon: Users, testId: "new-audit-report-cta-dist" },
  { id: "sampling", label: "Sampling", group: "setup", path: "/operations/new-audit-report/sampling", icon: ClipboardList, testId: "new-audit-report-cta-sampling" },
  { id: "key-metrics", label: "Key Metrics", group: "analysis", path: "/operations/new-audit-report/key-metrics", icon: BarChart3, testId: "new-audit-report-cta-metrics" },
  { id: "overall-analysis", label: "Overall Analysis", group: "analysis", path: "/operations/new-audit-report/overall-analysis", icon: PieChart, testId: "new-audit-report-cta-overall" },
  { id: "area-wise-summary", label: "Area-wise", group: "analysis", path: "/operations/new-audit-report/area-wise-summary", icon: Table2, testId: "new-audit-report-cta-area" },
  { id: "process-improvement", label: "Process Improvement", group: "analysis", path: "/operations/new-audit-report/process-improvement", icon: Lightbulb, testId: "new-audit-report-cta-pio" },
  { id: "outstanding-customer", label: "Outstanding Customer", group: "analysis", path: "/operations/new-audit-report/outstanding-customer", icon: Wallet, testId: "new-audit-report-cta-odue" },
  { id: "vendor-advances", label: "Vendor Advances", group: "analysis", path: "/operations/new-audit-report/vendor-advances", icon: HandCoins, testId: "new-audit-report-cta-uva" },
  { id: "action-taken-summary", label: "Action Taken", group: "analysis", path: "/operations/new-audit-report/action-taken-summary", icon: ListChecks, testId: "new-audit-report-cta-ats" },
  {
    id: "observation",
    label: "New Observation",
    editLabel: "Observations",
    group: "findings",
    path: "/operations/new-audit-report/observation",
    icon: FilePlus2,
    testId: "new-audit-report-cta-obs",
  },
];

const GROUPS = [
  { id: "overview", label: "Overview" },
  { id: "setup", label: "Setup" },
  { id: "analysis", label: "Analysis" },
  { id: "findings", label: "Findings" },
];

function pathMatches(pathname, itemPath) {
  const createBase = itemPath.split("?")[0];
  const suffix = createBase.startsWith(CREATE_AUDIT_REPORT_BASE)
    ? createBase.slice(CREATE_AUDIT_REPORT_BASE.length)
    : createBase;
  const createPath = `${CREATE_AUDIT_REPORT_BASE}${suffix}`;
  const editPath = `${EDIT_AUDIT_REPORT_BASE}${suffix}`;
  return (
    pathname === createPath
    || pathname.startsWith(`${createPath}/`)
    || pathname === editPath
    || pathname.startsWith(`${editPath}/`)
  );
}

/**
 * Grouped Create/Edit audit report section navigation.
 */
export default function NewAuditReportSectionNav({
  className,
  excludeIds = [],
  compact = false,
}) {
  const { withReportId, isEditMode } = useReportEditContext();
  const { pathname } = useLocation();
  const exclude = new Set(excludeIds);
  const items = NEW_AUDIT_REPORT_NAV.filter((item) => !exclude.has(item.id));

  return (
    <nav
      className={cn("space-y-3 border border-border bg-card/60 p-3", className)}
      data-testid="new-audit-report-section-nav"
      aria-label="Report sections"
    >
      {GROUPS.map((group) => {
        const groupItems = items.filter((item) => item.group === group.id);
        if (!groupItems.length) return null;
        return (
          <div key={group.id} className="space-y-1.5">
            <div className="eyebrow px-0.5">{group.label}</div>
            <div className="flex flex-wrap gap-1.5">
              {groupItems.map((item) => {
                const Icon = item.icon;
                const active = pathMatches(pathname, item.path);
                const label = isEditMode && item.editLabel ? item.editLabel : item.label;
                return (
                  <SecondaryButton
                    key={item.id}
                    as={Link}
                    to={withReportId(item.path)}
                    data-testid={item.testId}
                    className={cn(
                      compact ? "text-[10px] px-2 py-1" : "text-cta px-2.5 py-1.5",
                      active && "border-primary bg-secondary text-ink ring-1 ring-warn/60",
                    )}
                    aria-current={active ? "page" : undefined}
                  >
                    <Icon size={compact ? 11 : 12} /> {label}
                  </SecondaryButton>
                );
              })}
            </div>
          </div>
        );
      })}
    </nav>
  );
}
