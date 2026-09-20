import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * Shared context for Create New Audit Report vs Edit uploaded report.
 * When `reportId` is present in the query string, section editors load/save that report in place.
 */
export function useReportEditContext() {
  const [searchParams] = useSearchParams();
  const reportId = (searchParams.get("reportId") || "").trim();
  const isEditMode = Boolean(reportId);

  const withReportId = useMemo(() => {
    return (path) => {
      if (!reportId) return path;
      const sep = path.includes("?") ? "&" : "?";
      return `${path}${sep}reportId=${encodeURIComponent(reportId)}`;
    };
  }, [reportId]);

  const apiParams = useMemo(
    () => (isEditMode ? { report_id: reportId } : {}),
    [isEditMode, reportId],
  );

  const savePayload = useMemo(() => {
    return (base = {}) => (isEditMode ? { ...base, report_id: reportId } : base);
  }, [isEditMode, reportId]);

  return {
    reportId,
    isEditMode,
    withReportId,
    apiParams,
    savePayload,
    hubPath: withReportId("/operations/new-audit-report"),
    previewPath: withReportId("/operations/new-audit-report/preview"),
    backToReportPath: reportId
      ? `/operations/audit-observations?reportId=${encodeURIComponent(reportId)}`
      : "/operations/audit-observations",
  };
}
