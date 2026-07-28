/** Session-scoped CFO AI Insights cache (survives page navigation within the tab). */

export const CFO_INSIGHTS_CACHE_KEY = "ota_cfo_ai_insights_v1";

export function readCfoInsightsCache(filterKey) {
  try {
    const raw = sessionStorage.getItem(CFO_INSIGHTS_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.insights) return null;
    if (filterKey != null && parsed.filterKey !== filterKey) return null;
    return {
      insights: parsed.insights,
      open: parsed.open || "cfo-insights",
      filterKey: parsed.filterKey,
      savedAt: parsed.savedAt || null,
    };
  } catch {
    return null;
  }
}

export function writeCfoInsightsCache(filterKey, insights, open = "cfo-insights") {
  if (!insights) return;
  try {
    sessionStorage.setItem(
      CFO_INSIGHTS_CACHE_KEY,
      JSON.stringify({
        filterKey: filterKey ?? "",
        insights,
        open: open || "cfo-insights",
        savedAt: Date.now(),
      })
    );
  } catch {
    /* quota / private mode */
  }
}

export function clearCfoInsightsCache() {
  try {
    sessionStorage.removeItem(CFO_INSIGHTS_CACHE_KEY);
  } catch {
    /* ignore */
  }
}
