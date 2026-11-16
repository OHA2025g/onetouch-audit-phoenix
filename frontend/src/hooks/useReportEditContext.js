import { useEffect, useMemo } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";

export const CREATE_AUDIT_REPORT_BASE = "/operations/new-audit-report";
export const EDIT_AUDIT_REPORT_BASE = "/operations/edit-audit-report";

function isUnderBase(pathname, base) {
  return pathname === base || pathname.startsWith(`${base}/`);
}

function rewriteToBase(path, basePath) {
  const [pathnamePart, queryPart] = String(path || "").split("?");
  let suffix = pathnamePart;
  if (pathnamePart.startsWith(CREATE_AUDIT_REPORT_BASE)) {
    suffix = pathnamePart.slice(CREATE_AUDIT_REPORT_BASE.length);
  } else if (pathnamePart.startsWith(EDIT_AUDIT_REPORT_BASE)) {
    suffix = pathnamePart.slice(EDIT_AUDIT_REPORT_BASE.length);
  } else if (pathnamePart.startsWith("/")) {
    // Absolute non-report path — leave unchanged except query handling below
    const next = queryPart ? `${pathnamePart}?${queryPart}` : pathnamePart;
    return next;
  }
  const nextPath = `${basePath}${suffix || ""}`;
  return queryPart ? `${nextPath}?${queryPart}` : nextPath;
}

/**
 * Shared context for Create New Audit Report vs Edit existing report.
 * Mode comes from the URL path; `reportId` selects which report edit writes into.
 */
export function useReportEditContext() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const reportId = (searchParams.get("reportId") || "").trim();

  const isEditPath = isUnderBase(pathname, EDIT_AUDIT_REPORT_BASE);
  const isCreatePath = isUnderBase(pathname, CREATE_AUDIT_REPORT_BASE);
  const basePath = isEditPath ? EDIT_AUDIT_REPORT_BASE : CREATE_AUDIT_REPORT_BASE;
  /** True when editing a concrete report (path + reportId). */
  const isEditMode = isEditPath && Boolean(reportId);

  // Old create bookmarks with ?reportId=… → matching edit URL
  useEffect(() => {
    if (!isCreatePath || !reportId) return;
    const suffix = pathname.slice(CREATE_AUDIT_REPORT_BASE.length);
    const qs = searchParams.toString();
    navigate(`${EDIT_AUDIT_REPORT_BASE}${suffix}${qs ? `?${qs}` : ""}`, { replace: true });
  }, [isCreatePath, reportId, pathname, searchParams, navigate]);

  // Edit section pages require a report — send users back to the picker hub
  useEffect(() => {
    if (!isEditPath || reportId) return;
    if (pathname === EDIT_AUDIT_REPORT_BASE) return;
    navigate(EDIT_AUDIT_REPORT_BASE, { replace: true });
  }, [isEditPath, reportId, pathname, navigate]);

  const withReportId = useMemo(() => {
    return (path) => {
      let next = rewriteToBase(path, basePath);
      const [pathOnly, existingQuery = ""] = next.split("?");
      const params = new URLSearchParams(existingQuery);
      params.delete("reportId");
      if (isEditPath && reportId) {
        params.set("reportId", reportId);
      }
      const qs = params.toString();
      return qs ? `${pathOnly}?${qs}` : pathOnly;
    };
  }, [basePath, isEditPath, reportId]);

  const apiParams = useMemo(
    () => (isEditMode ? { report_id: reportId } : {}),
    [isEditMode, reportId],
  );

  const savePayload = useMemo(() => {
    return (base = {}) => (isEditMode ? { ...base, report_id: reportId } : base);
  }, [isEditMode, reportId]);

  return {
    reportId,
    isEditPath,
    isCreatePath,
    isEditMode,
    basePath,
    withReportId,
    apiParams,
    savePayload,
    hubPath: withReportId(basePath),
    previewPath: withReportId(`${basePath}/preview`),
    backToReportPath: reportId
      ? `/operations/audit-observations?reportId=${encodeURIComponent(reportId)}`
      : "/operations/audit-observations",
  };
}
