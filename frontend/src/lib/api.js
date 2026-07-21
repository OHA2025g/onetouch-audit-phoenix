// Centralized API client
import axios from "axios";

const BACKEND = process.env.REACT_APP_BACKEND_URL;
export const API_BASE = `${BACKEND}/api`;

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

/** Authenticated binary download (XLSX / PDF exports). */
export async function downloadExport(path, filename, params = {}) {
  const res = await api.get(path, { params, responseType: "blob" });
  const blob = new Blob([res.data], { type: res.headers["content-type"] || "application/octet-stream" });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  const cd = res.headers["content-disposition"] || "";
  const m = /filename="?([^"]+)"?/i.exec(cd);
  a.download = m?.[1] || filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
