import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useReportEditContext } from "@/hooks/useReportEditContext";
import NewAuditReportSectionNav from "@/components/NewAuditReportSectionNav";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, SectionHeader, SecondaryButton } from "@/components/Atoms";
import BackgroundSlidePreview from "@/components/BackgroundSlidePreview";
import RiskRatingSlidePreview from "@/components/RiskRatingSlidePreview";
import DistributionSlidePreview from "@/components/DistributionSlidePreview";
import SamplingSlidePreview from "@/components/SamplingSlidePreview";
import KeyMetricsSlidePreview from "@/components/KeyMetricsSlidePreview";
import OverallAnalysisSlidePreview from "@/components/OverallAnalysisSlidePreview";
import AreaWiseSummarySlidePreview from "@/components/AreaWiseSummarySlidePreview";
import ProcessImprovementSlidePreview from "@/components/ProcessImprovementSlidePreview";
import OutstandingCustomerSlidePreview from "@/components/OutstandingCustomerSlidePreview";
import VendorAdvancesSlidePreview from "@/components/VendorAdvancesSlidePreview";
import ActionTakenSummarySlidePreview from "@/components/ActionTakenSummarySlidePreview";
import ObservationSlidePreview from "@/components/ObservationSlidePreview";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import { ArrowLeft, Eye, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";

function SlideChrome({ slideNo, title, children, editTo }) {
  return (
    <section className="space-y-2 scroll-mt-24" id={`slide-${slideNo}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-[10px] mono uppercase text-muted-foreground">
          Slide {slideNo} · {title}
        </div>
        {editTo ? (
          <SecondaryButton as={Link} to={editTo} className="text-[10px]">
            Edit
          </SecondaryButton>
        ) : null}
      </div>
      {children}
    </section>
  );
}

export default function NewAuditReportPreview() {
  const { isEditMode, withReportId, hubPath, apiParams, backToReportPath } = useReportEditContext();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data: preview } = await api.get("/audit-observations/manual/preview", { params: apiParams });
      setData(preview);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Could not load report preview"));
    } finally {
      setLoading(false);
    }
  }, [apiParams]);

  useEffect(() => {
    load();
  }, [load]);

  const slides = data?.slides || [];
  const auditor = data?.auditor || "N.A. Shah Associates LLP";

  return (
    <div className="space-y-4" data-testid="new-audit-report-preview">
      <SectionHeader
        eyebrow={isEditMode ? "Edit report sections" : "Create New Audit Report"}
        title="Report preview"
        subtitle="Full Sample-5 style preview of Background through Action taken summary and Observations"
        right={
          <div className="flex flex-wrap gap-2">
            {isEditMode ? (
              <SecondaryButton as={Link} to={backToReportPath}>
                <ArrowLeft size={14} /> Back to report
              </SecondaryButton>
            ) : null}
            <SecondaryButton as={Link} to={hubPath}>
              <ArrowLeft size={14} /> {isEditMode ? "Sections hub" : "New Audit Report"}
            </SecondaryButton>
            <SecondaryButton type="button" onClick={load} disabled={loading}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
          </div>
        }
      />

      <NewAuditReportSectionNav />

      <Card className="p-4 flex flex-wrap items-center gap-3 border-t-[3px] border-t-warn">
        <Eye size={16} className="text-warn" />
        <div className="text-sm min-w-0 flex-1">
          <div className="font-medium text-ink">{data?.title || "New Audit Report — Preview"}</div>
          <div className="text-xs text-muted-foreground">
            {loading
              ? "Loading…"
              : `${data?.slide_count || 0} slides · ${data?.observation_count || 0} observations · ${auditor}`}
          </div>
        </div>
      </Card>

      {loading ? (
        <Loading />
      ) : (
        <div className="space-y-8 max-w-5xl mx-auto pb-10">
          {slides.map((slide) => {
            if (slide.kind === "background") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/background")}
                >
                  <BackgroundSlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "risk_rating") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/risk-rating")}
                >
                  <RiskRatingSlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "distribution") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/distribution")}
                >
                  <DistributionSlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "sampling") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/sampling")}
                >
                  <SamplingSlidePreview
                    page={slide.fields?.page}
                    note={slide.fields?.note}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "key_metrics") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/key-metrics")}
                >
                  <KeyMetricsSlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "overall_analysis") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/overall-analysis")}
                >
                  <OverallAnalysisSlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "area_wise_summary") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/area-wise-summary")}
                >
                  <AreaWiseSummarySlidePreview
                    fields={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "process_improvement") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/process-improvement")}
                >
                  <ProcessImprovementSlidePreview
                    item={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "outstanding_customer") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/outstanding-customer")}
                >
                  <OutstandingCustomerSlidePreview
                    item={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "vendor_advances") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/vendor-advances")}
                >
                  <VendorAdvancesSlidePreview
                    item={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "action_taken_summary") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/action-taken-summary")}
                >
                  <ActionTakenSummarySlidePreview
                    item={slide.fields}
                    auditor={auditor}
                    slideNo={slide.slide_no}
                  />
                </SlideChrome>
              );
            }
            if (slide.kind === "observation") {
              return (
                <SlideChrome
                  key={slide.id}
                  slideNo={slide.slide_no}
                  title={slide.title}
                  editTo={withReportId("/operations/new-audit-report/observation")}
                >
                  <ObservationSlidePreview
                    observation={slide.observation}
                    slideNo={slide.slide_no}
                  />
                  {slide.workflow_status ? (
                    <div className={cn("text-[10px] mono uppercase text-muted-foreground mt-1")}>
                      Status: {String(slide.workflow_status).replace(/_/g, " ")}
                    </div>
                  ) : null}
                </SlideChrome>
              );
            }
            return null;
          })}

          {!slides.length ? (
            <Card className="p-8 text-center text-sm text-muted-foreground">
              No slides yet. Create Background through Action taken summary or Observations first.
            </Card>
          ) : null}
        </div>
      )}
    </div>
  );
}
