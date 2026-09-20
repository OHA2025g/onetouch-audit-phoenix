import React from "react";
import { Link, useLocation } from "react-router-dom";
import { PrimaryButton } from "@/components/Atoms";
import { useReportEditContext } from "@/hooks/useReportEditContext";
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
  { id: "preview", label: "Preview Report", path: "/operations/new-audit-report/preview", icon: Eye, testId: "new-audit-report-cta-preview" },
  { id: "background", label: "Background Section", path: "/operations/new-audit-report/background", icon: BookMarked, testId: "new-audit-report-cta-bg" },
  { id: "risk-rating", label: "Risk Rating", path: "/operations/new-audit-report/risk-rating", icon: Shield, testId: "new-audit-report-cta-risk" },
  { id: "distribution", label: "Distribution List", path: "/operations/new-audit-report/distribution", icon: Users, testId: "new-audit-report-cta-dist" },
  { id: "sampling", label: "Sampling Summary", path: "/operations/new-audit-report/sampling", icon: ClipboardList, testId: "new-audit-report-cta-sampling" },
  { id: "key-metrics", label: "Key Metrics", path: "/operations/new-audit-report/key-metrics", icon: BarChart3, testId: "new-audit-report-cta-metrics" },
  { id: "overall-analysis", label: "Overall Analysis", path: "/operations/new-audit-report/overall-analysis", icon: PieChart, testId: "new-audit-report-cta-overall" },
  { id: "area-wise-summary", label: "Area-wise Summary", path: "/operations/new-audit-report/area-wise-summary", icon: Table2, testId: "new-audit-report-cta-area" },
  { id: "process-improvement", label: "Process Improvement", path: "/operations/new-audit-report/process-improvement", icon: Lightbulb, testId: "new-audit-report-cta-pio" },
  { id: "outstanding-customer", label: "Outstanding Customer", path: "/operations/new-audit-report/outstanding-customer", icon: Wallet, testId: "new-audit-report-cta-odue" },
  { id: "vendor-advances", label: "Vendor Advances", path: "/operations/new-audit-report/vendor-advances", icon: HandCoins, testId: "new-audit-report-cta-uva" },
  { id: "action-taken-summary", label: "Action Taken", path: "/operations/new-audit-report/action-taken-summary", icon: ListChecks, testId: "new-audit-report-cta-ats" },
  { id: "observation", label: "New Observation", path: "/operations/new-audit-report/observation", icon: FilePlus2, testId: "new-audit-report-cta-obs" },
];

function pathMatches(pathname, itemPath) {
  const base = itemPath.split("?")[0];
  return pathname === base || pathname.startsWith(`${base}/`);
}

/**
 * Persistent Create New Audit Report / Edit sections navigation.
 * Keeps every section option available while editing any one section.
 */
export default function NewAuditReportSectionNav({
  className,
  excludeIds = [],
  compact = false,
}) {
  const { withReportId } = useReportEditContext();
  const { pathname } = useLocation();
  const exclude = new Set(excludeIds);

  return (
    <div
      className={cn("flex flex-wrap gap-2", className)}
      data-testid="new-audit-report-section-nav"
    >
      {NEW_AUDIT_REPORT_NAV.filter((item) => !exclude.has(item.id)).map((item) => {
        const Icon = item.icon;
        const active = pathMatches(pathname, item.path);
        return (
          <PrimaryButton
            key={item.id}
            as={Link}
            to={withReportId(item.path)}
            data-testid={item.testId}
            className={cn(
              compact && "text-[11px] px-2 py-1",
              active && "ring-2 ring-offset-1 ring-warn",
            )}
            aria-current={active ? "page" : undefined}
          >
            <Icon size={compact ? 11 : 12} /> {item.label}
          </PrimaryButton>
        );
      })}
    </div>
  );
}
