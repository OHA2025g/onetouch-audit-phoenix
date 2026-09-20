import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, SecondaryButton, PrimaryButton } from "@/components/Atoms";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { FilePlus2, FileText, ArrowRight, ArrowLeft, BookMarked, Shield, Users, Eye, ClipboardList, BarChart3, PieChart, Table2, Lightbulb, Wallet, HandCoins, ListChecks } from "lucide-react";
import { toast } from "sonner";

const ACTIONS = [
  {
    title: "Preview whole report",
    blurb:
      "Open a full Sample-5 style preview of everything authored so far — Background through Action taken summary and Observations.",
    to: "/operations/new-audit-report/preview",
    icon: Eye,
    cta: "Preview report →",
    primary: true,
  },
  {
    title: "Background Section",
    blurb:
      "Generate the Background slide — Scope of work, Objectives of audit, and Management responsibility — with live Sample-5 style preview.",
    to: "/operations/new-audit-report/background",
    icon: BookMarked,
    cta: "Create Background section →",
    editCta: "Edit Background section →",
    primary: true,
  },
  {
    title: "Risk rating methodology",
    blurb:
      "Generate the Risk rating methodology slide — High/Medium/Low/Recommendatory/Informative ratings, New/Repeat legends, and People/Process/System categories.",
    to: "/operations/new-audit-report/risk-rating",
    icon: Shield,
    cta: "Create Risk rating section →",
    editCta: "Edit Risk rating section →",
    primary: true,
  },
  {
    title: "Report distribution list",
    blurb:
      "Generate the Report distribution list slide — Draft & Final / Final report recipients with designations and circulation note.",
    to: "/operations/new-audit-report/distribution",
    icon: Users,
    cta: "Create distribution list →",
    editCta: "Edit distribution list →",
    primary: true,
  },
  {
    title: "Audit scope and sampling summary",
    blurb:
      "Generate the 4-page sampling summary — Population, Samples, and % coverage for Revenue, RA bills, Statutory, Expenses, and Finance checkpoints.",
    to: "/operations/new-audit-report/sampling",
    icon: ClipboardList,
    cta: "Create sampling summary →",
    editCta: "Edit sampling summary →",
    primary: true,
  },
  {
    title: "Key metrics snapshot",
    blurb:
      "Generate the Audit score slide — Process / Action taken / Total score and Audit tier rating across Q1–Q2 and Q3–Q4 periods.",
    to: "/operations/new-audit-report/key-metrics",
    icon: BarChart3,
    cta: "Create key metrics →",
    editCta: "Edit key metrics →",
    primary: true,
  },
  {
    title: "Overall analysis",
    blurb:
      "Generate the Overall analysis slide — Area-wise Risk Rating and Root Cause counts with slide references and auto Total row.",
    to: "/operations/new-audit-report/overall-analysis",
    icon: PieChart,
    cta: "Create overall analysis →",
    editCta: "Edit overall analysis →",
    primary: true,
  },
  {
    title: "Area-wise summary",
    blurb:
      "Generate the Area-wise summary of observations & recommendations — Root Cause, color-coded Risk Rating, New/Repeat, and slide refs.",
    to: "/operations/new-audit-report/area-wise-summary",
    icon: Table2,
    cta: "Create area-wise summary →",
    editCta: "Edit area-wise summary →",
    primary: true,
  },
  {
    title: "Process Improvement Opportunities",
    blurb:
      "Generate Recommendatory PIO slides — Area, Audit Remarks (Background + Recommendation), Management response, Person Responsible and Target date.",
    to: "/operations/new-audit-report/process-improvement",
    icon: Lightbulb,
    cta: "Create process improvement →",
    editCta: "Edit process improvement →",
    primary: true,
  },
  {
    title: "Outstanding customer due",
    blurb:
      "Generate Informative outstanding dues slides — ageing analysis, notes, and top customer outstanding with CRM remarks.",
    to: "/operations/new-audit-report/outstanding-customer",
    icon: Wallet,
    cta: "Create outstanding customer →",
    editCta: "Edit outstanding customer →",
    primary: true,
  },
  {
    title: "Unadjusted vendor advances",
    blurb:
      "Generate Medium / Repeat vendor advance slides — accounting pending and invoice follow-up schedules with ageing and nature.",
    to: "/operations/new-audit-report/vendor-advances",
    icon: HandCoins,
    cta: "Create vendor advances →",
    editCta: "Edit vendor advances →",
    primary: true,
  },
  {
    title: "Action taken summary",
    blurb:
      "Generate the Action taken summary for previous audit observations — area status table plus implemented and not-implemented points.",
    to: "/operations/new-audit-report/action-taken-summary",
    icon: ListChecks,
    cta: "Create action taken summary →",
    editCta: "Edit action taken summary →",
    primary: true,
  },
  {
    title: "New Observation",
    blurb:
      "Author a new audit observation in 3 steps — auditor draft, management response, then final save into a report library with PDF / Word / Image download.",
    to: "/operations/new-audit-report/observation",
    icon: FilePlus2,
    cta: "Create observation →",
    editCta: "Edit / add observation →",
    primary: true,
  },
];

export default function NewAuditReport() {
  const { isEditMode, withReportId, backToReportPath, reportId } = useReportEditContext();
  const [reportLabel, setReportLabel] = useState("");

  useEffect(() => {
    if (!isEditMode) {
      setReportLabel("");
      return;
    }
    let cancelled = false;
    (async () => {
      try {
        const { data } = await api.get(`/audit-observations/${reportId}`);
        if (!cancelled) {
          setReportLabel(data.entity || data.title || data.source_filename || reportId);
        }
      } catch (e) {
        if (!cancelled) {
          setReportLabel(reportId);
          toast.error(apiErrorMessage(e, "Could not load report"));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [isEditMode, reportId]);

  return (
    <div data-testid="new-audit-report" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Operations"
        title={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        subtitle={
          isEditMode
            ? `Edit structured Sample-5 sections for “${reportLabel || "uploaded report"}” — same editors as Create New Audit Report; Save writes directly to this report.`
            : "Build a new Internal Audit report by authoring observations and assembling them into a report library."
        }
        right={
          <div className="flex flex-wrap gap-2">
            {isEditMode ? (
              <SecondaryButton as={Link} to={backToReportPath} data-testid="new-audit-report-back-aom">
                <ArrowLeft size={12} /> Back to report
              </SecondaryButton>
            ) : (
              <SecondaryButton as={Link} to="/operations" data-testid="new-audit-report-back">
                <ArrowLeft size={12} /> Operations Hub
              </SecondaryButton>
            )}
            <NewAuditReportSectionNav />
          </div>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {ACTIONS.map((action) => {
          const Icon = action.icon || FileText;
          const to = withReportId(action.to);
          const cta = isEditMode && action.editCta ? action.editCta : action.cta;
          return (
            <Card key={action.to} className="p-5 flex flex-col gap-3 hover:border-warn/50 transition-colors">
              <div className="flex items-start gap-3">
                <div className="w-9 h-9 rounded-md bg-secondary flex items-center justify-center shrink-0">
                  <Icon size={16} className="text-ink" />
                </div>
                <div className="min-w-0">
                  <div className="font-semibold text-sm text-ink">{action.title}</div>
                  <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{action.blurb}</p>
                </div>
              </div>
              <div className="mt-auto pt-1">
                <PrimaryButton as={Link} to={to} className="w-full justify-between">
                  <span>{cta}</span>
                  <ArrowRight size={14} />
                </PrimaryButton>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
