// Centralized API client
import axios from "axios";

// Empty/undefined REACT_APP_BACKEND_URL → same-origin /api (nginx proxy in Docker)
const BACKEND = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/$/, "");
export const API_BASE = BACKEND ? `${BACKEND}/api` : "/api";

export const api = axios.create({
  baseURL: API_BASE,
  headers: { "Content-Type": "application/json" },
});

// attach token from localStorage
api.interceptors.request.use((config) => {
  const t = localStorage.getItem("ota_token");
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

// Stale JWT (e.g. after secret rotate) → clear session and return to login
api.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err?.response?.status;
    const url = String(err?.config?.url || "");
    const isAuthAttempt = url.includes("/auth/login") || url.includes("/auth/demo-login");
    // TopBar role switcher - failure should not force logout
    const isOptionalAuthUsers = url.includes("/auth/users");
    if (status === 401 && !isAuthAttempt && !isOptionalAuthUsers && typeof window !== "undefined") {
      const path = window.location.pathname || "";
      if (path !== "/login" && path !== "/workspace") {
        localStorage.removeItem("ota_token");
        localStorage.removeItem("ota_user");
        window.location.assign("/login");
      }
    }
    return Promise.reject(err);
  },
);

export const fmtINR = (v) => {
  if (v === null || v === undefined || isNaN(v)) return "-";
  const abs = Math.abs(v);
  if (abs >= 1e7) return `₹${(v / 1e7).toFixed(2)} Cr`;
  if (abs >= 1e5) return `₹${(v / 1e5).toFixed(2)} L`;
  if (abs >= 1e3) return `₹${(v / 1e3).toFixed(1)} K`;
  return `₹${v.toFixed(0)}`;
};

export const fmtNum = (v) => {
  if (v === null || v === undefined || isNaN(v)) return "-";
  return Number(v).toLocaleString("en-IN");
};

export const fmtPct = (v) => (v === null || v === undefined ? "-" : `${Number(v).toFixed(1)}%`);

/** Normalize FastAPI / axios error payloads into a safe toast string. */
export function apiErrorMessage(err, fallback = "Request failed") {
  const detail = err?.response?.data?.detail ?? err?.response?.data?.message ?? err?.message;
  if (detail == null || detail === "") return fallback;
  if (typeof detail === "string") return detail;
  if (typeof detail === "object") {
    if (typeof detail.message === "string" && detail.message) return detail.message;
    if (typeof detail.msg === "string" && detail.msg) return detail.msg;
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) => {
          if (typeof item === "string") return item;
          if (item && typeof item.msg === "string") return item.msg;
          if (item && typeof item.message === "string") return item.message;
          return null;
        })
        .filter(Boolean);
      if (parts.length) return parts.join("; ");
    }
    try {
      return JSON.stringify(detail);
    } catch {
      return fallback;
    }
  }
  return String(detail);
}

/** Authenticated binary download (XLSX / PDF / document attachments). */
export async function downloadExport(path, filename, params = {}) {
  try {
    const res = await api.get(path, { params, responseType: "blob" });
    const contentType = String(res.headers["content-type"] || "");
    const disposition = String(res.headers["content-disposition"] || "");
    const hasFilename = /filename=/i.test(disposition);
    // FastAPI errors are JSON blobs — don't treat real text/csv downloads as errors
    if (contentType.includes("application/json") && !hasFilename) {
      const text = await res.data.text();
      let detail = text;
      try {
        const parsed = JSON.parse(text);
        detail = parsed.detail || parsed.message || text;
      } catch {
        /* keep raw text */
      }
      throw new Error(typeof detail === "string" ? detail : "Export failed");
    }
    const blob = new Blob([res.data], { type: contentType || "application/octet-stream" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const m = /filename\*?=(?:UTF-8''|")?([^\";]+)"?/i.exec(disposition);
    a.download = decodeURIComponent(m?.[1] || filename);
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  } catch (err) {
    // Axios may wrap blob error bodies
    const data = err?.response?.data;
    if (data instanceof Blob) {
      try {
        const text = await data.text();
        const parsed = JSON.parse(text);
        const detail = parsed.detail || parsed.message || text;
        throw new Error(typeof detail === "string" ? detail : "Export failed");
      } catch (inner) {
        if (inner instanceof Error && inner.message !== "Export failed") throw inner;
      }
    }
    throw err;
  }
}
