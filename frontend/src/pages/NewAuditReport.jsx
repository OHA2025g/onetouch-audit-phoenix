import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, SecondaryButton, PrimaryButton } from "@/components/Atoms";
import {
  CREATE_AUDIT_REPORT_BASE,
  EDIT_AUDIT_REPORT_BASE,
  useReportEditContext,
} from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import {
  FilePlus2, FileText, ArrowRight, ArrowLeft, BookMarked, Shield, Users, Eye,
  ClipboardList, BarChart3, PieChart, Table2, Lightbulb, Wallet, HandCoins, ListChecks,
} from "lucide-react";
import { toast } from "sonner";

const ACTIONS = [
  {
    title: "Preview whole report",
    blurb:
      "Open a full Sample-5 style preview of everything authored so far — Background through Action taken summary and Observations.",
    to: `${CREATE_AUDIT_REPORT_BASE}/preview`,
    icon: Eye,
    cta: "Preview report →",
    primary: true,
  },
  {
    title: "Background Section",
    blurb:
      "Generate the Background slide — Scope of work, Objectives of audit, and Management responsibility — with live Sample-5 style preview.",
    to: `${CREATE_AUDIT_REPORT_BASE}/background`,
    icon: BookMarked,
    cta: "Create Background section →",
    editCta: "Edit Background section →",
    primary: true,
  },
  {
    title: "Risk rating methodology",
    blurb:
      "Generate the Risk rating methodology slide — High/Medium/Low/Recommendatory/Informative ratings, New/Repeat legends, and People/Process/System categories.",
    to: `${CREATE_AUDIT_REPORT_BASE}/risk-rating`,
    icon: Shield,
    cta: "Create Risk rating section →",
    editCta: "Edit Risk rating section →",
    primary: true,
  },
  {
    title: "Report distribution list",
    blurb:
      "Generate the Report distribution list slide — Draft & Final / Final report recipients with designations and circulation note.",
    to: `${CREATE_AUDIT_REPORT_BASE}/distribution`,
    icon: Users,
    cta: "Create distribution list →",
    editCta: "Edit distribution list →",
    primary: true,
  },
  {
    title: "Audit scope and sampling summary",
    blurb:
      "Generate the 4-page sampling summary — Population, Samples, and % coverage for Revenue, RA bills, Statutory, Expenses, and Finance checkpoints.",
    to: `${CREATE_AUDIT_REPORT_BASE}/sampling`,
    icon: ClipboardList,
    cta: "Create sampling summary →",
    editCta: "Edit sampling summary →",
    primary: true,
  },
  {
    title: "Key metrics snapshot",
    blurb:
      "Generate the Audit score slide — Process / Action taken / Total score and Audit tier rating across Q1–Q2 and Q3–Q4 periods.",
    to: `${CREATE_AUDIT_REPORT_BASE}/key-metrics`,
    icon: BarChart3,
    cta: "Create key metrics →",
    editCta: "Edit key metrics →",
    primary: true,
  },
  {
    title: "Overall analysis",
    blurb:
      "Generate the Overall analysis slide — Area-wise Risk Rating and Root Cause counts with slide references and auto Total row.",
    to: `${CREATE_AUDIT_REPORT_BASE}/overall-analysis`,
    icon: PieChart,
    cta: "Create overall analysis →",
    editCta: "Edit overall analysis →",
    primary: true,
  },
  {
    title: "Area-wise summary",
    blurb:
      "Generate the Area-wise summary of observations & recommendations — Root Cause, color-coded Risk Rating, New/Repeat, and slide refs.",
    to: `${CREATE_AUDIT_REPORT_BASE}/area-wise-summary`,
    icon: Table2,
    cta: "Create area-wise summary →",
    editCta: "Edit area-wise summary →",
    primary: true,
  },
  {
    title: "Process Improvement Opportunities",
    blurb:
      "Generate Recommendatory PIO slides — Area, Audit Remarks (Background + Recommendation), Management response, Person Responsible and Target date.",
    to: `${CREATE_AUDIT_REPORT_BASE}/process-improvement`,
    icon: Lightbulb,
    cta: "Create process improvement →",
    editCta: "Edit process improvement →",
    primary: true,
  },
  {
    title: "Outstanding customer due",
    blurb:
      "Generate Informative outstanding dues slides — ageing analysis, notes, and top customer outstanding with CRM remarks.",
    to: `${CREATE_AUDIT_REPORT_BASE}/outstanding-customer`,
    icon: Wallet,
    cta: "Create outstanding customer →",
    editCta: "Edit outstanding customer →",
    primary: true,
  },
  {
    title: "Unadjusted vendor advances",
    blurb:
      "Generate Medium / Repeat vendor advance slides — accounting pending and invoice follow-up schedules with ageing and nature.",
    to: `${CREATE_AUDIT_REPORT_BASE}/vendor-advances`,
    icon: HandCoins,
    cta: "Create vendor advances →",
    editCta: "Edit vendor advances →",
    primary: true,
  },
  {
    title: "Action taken summary",
    blurb:
      "Generate the Action taken summary for previous audit observations — area status table plus implemented and not-implemented points.",
    to: `${CREATE_AUDIT_REPORT_BASE}/action-taken-summary`,
    icon: ListChecks,
    cta: "Create action taken summary →",
    editCta: "Edit action taken summary →",
    primary: true,
  },
  {
    title: "New Observation",
    editTitle: "Observations",
    blurb:
      "Author a new audit observation in 3 steps — auditor draft, management response, then final save into a report library with PDF / Word / Image download.",
    editBlurb:
      "Open and edit observations already on this uploaded report, or add another finding with the same 3-step workflow.",
    to: `${CREATE_AUDIT_REPORT_BASE}/observation`,
    icon: FilePlus2,
    cta: "Create observation →",
    editCta: "Edit / add observation →",
    primary: true,
  },
];

function ReportPicker() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      try {
        const { data } = await api.get("/audit-observations", { params: { limit: 100 } });
        const list = (data.items || []).filter(
          (r) => r.seed_key !== "seed:manual_observations_workspace",
        );
        if (!cancelled) setItems(list);
      } catch (e) {
        if (!cancelled) {
          setItems([]);
          toast.error(apiErrorMessage(e, "Could not load report library"));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <Card className="p-5 space-y-4" data-testid="edit-audit-report-picker">
      <div>
        <div className="font-semibold text-sm text-ink">Choose a report to edit</div>
        <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
          Select an uploaded Internal Audit report from the library. Section editors will save directly into that report.
        </p>
      </div>
      {loading ? (
        <div className="text-sm text-muted-foreground">Loading report library…</div>
      ) : items.length === 0 ? (
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">
            No reports in the library yet. Upload a PDF in Audit Observation Management, or create a new report first.
          </p>
          <div className="flex flex-wrap gap-2">
            <SecondaryButton as={Link} to="/operations/audit-observations">
              Open Audit Observation Management
            </SecondaryButton>
            <PrimaryButton as={Link} to={CREATE_AUDIT_REPORT_BASE}>
              Create New Audit Report
            </PrimaryButton>
          </div>
        </div>
      ) : (
        <div className="divide-y divide-border border border-border">
          {items.map((item) => {
            const label = item.entity || item.title || item.source_filename || item.id;
            const meta = [item.period, item.source_filename].filter(Boolean).join(" · ");
            return (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 px-3 py-3 hover:bg-secondary/40"
                data-testid={`edit-report-pick-${item.id}`}
              >
                <div className="min-w-0">
                  <div className="text-sm font-medium text-ink truncate">{label}</div>
                  <div className="mono text-[10px] uppercase text-muted-foreground truncate">
                    {meta || item.id}
                  </div>
                </div>
                <PrimaryButton
                  as={Link}
                  to={`${EDIT_AUDIT_REPORT_BASE}?reportId=${encodeURIComponent(item.id)}`}
                >
                  Edit sections <ArrowRight size={14} />
                </PrimaryButton>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}

function SectionCards({ isEditMode, withReportId }) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
      {ACTIONS.map((action) => {
        const Icon = action.icon || FileText;
        const to = withReportId(action.to);
        const cta = isEditMode && action.editCta ? action.editCta : action.cta;
        const title = isEditMode && action.editTitle ? action.editTitle : action.title;
        const blurb = isEditMode && action.editBlurb ? action.editBlurb : action.blurb;
        return (
          <Card key={action.to} className="p-5 flex flex-col gap-3 hover:border-warn/50 transition-colors">
            <div className="flex items-start gap-3">
              <div className="w-9 h-9 rounded-md bg-secondary flex items-center justify-center shrink-0">
                <Icon size={16} className="text-ink" />
              </div>
              <div className="min-w-0">
                <div className="font-semibold text-sm text-ink">{title}</div>
                <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{blurb}</p>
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
  );
}

export default function NewAuditReport() {
  const { isEditPath, isEditMode, withReportId, backToReportPath, reportId } = useReportEditContext();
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

  if (isEditPath && !reportId) {
    return (
      <div data-testid="edit-audit-report" className="space-y-6 fade-up">
        <SectionHeader
          eyebrow="Operations"
          title="Edit Audit Report"
          subtitle="Pick an existing Internal Audit report from the library, then edit its Sample-5 sections."
          right={
            <div className="flex flex-wrap gap-2">
              <SecondaryButton as={Link} to="/operations" data-testid="edit-audit-report-back">
                <ArrowLeft size={12} /> Operations Hub
              </SecondaryButton>
              <SecondaryButton as={Link} to={CREATE_AUDIT_REPORT_BASE}>
                Create new instead
              </SecondaryButton>
            </div>
          }
        />
        <ReportPicker />
      </div>
    );
  }

  return (
    <div
      data-testid={isEditMode ? "edit-audit-report" : "new-audit-report"}
      className="space-y-6 fade-up"
    >
      <SectionHeader
        eyebrow="Operations"
        title={isEditMode ? "Edit Audit Report" : "Create New Audit Report"}
        subtitle={
          isEditMode
            ? `Edit structured Sample-5 sections for “${reportLabel || "uploaded report"}”. Saves write directly to this report.`
            : "Build a new Internal Audit report by authoring sections and observations into a report library."
        }
        right={
          <div className="flex flex-wrap gap-2">
            {isEditMode ? (
              <>
                <SecondaryButton as={Link} to={backToReportPath} data-testid="new-audit-report-back-aom">
                  <ArrowLeft size={12} /> Back to report
                </SecondaryButton>
                <SecondaryButton as={Link} to={EDIT_AUDIT_REPORT_BASE} data-testid="edit-audit-report-change">
                  Change report
                </SecondaryButton>
              </>
            ) : (
              <SecondaryButton as={Link} to="/operations" data-testid="new-audit-report-back">
                <ArrowLeft size={12} /> Operations Hub
              </SecondaryButton>
            )}
            {(isEditMode || !isEditPath) && <NewAuditReportSectionNav />}
          </div>
        }
      />

      <SectionCards isEditMode={isEditMode} withReportId={withReportId} />
    </div>
  );
}
