import React, { createContext, useContext, useState } from "react";
import { api } from "./api";
import { clearCfoInsightsCache } from "./cfoInsightsCache";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem("ota_user") || "null"); } catch { return null; }
  });
  const [loading, setLoading] = useState(false);

  const persistSession = (data) => {
    localStorage.setItem("ota_token", data.token);
    localStorage.setItem("ota_user", JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  };

  const login = async (email, password) => {
    setLoading(true);
    try {
      const { data } = await api.post("/auth/login", { email, password });
      return persistSession(data);
    } finally { setLoading(false); }
  };

  const demoLogin = async (email) => {
    setLoading(true);
    try {
      const { data } = await api.post("/auth/demo-login", { email });
      return persistSession(data);
    } finally { setLoading(false); }
  };

  /** After OIDC callback - token already minted by backend. */
  const acceptToken = async (token) => {
    setLoading(true);
    try {
      localStorage.setItem("ota_token", token);
      const { data } = await api.get("/auth/me");
      const u = data.user;
      localStorage.setItem("ota_user", JSON.stringify(u));
      setUser(u);
      return u;
    } finally {
      setLoading(false);
    }
  };

  const logout = () => {
    localStorage.removeItem("ota_token");
    localStorage.removeItem("ota_user");
    clearCfoInsightsCache();
    setUser(null);
  };

  const switchUser = async (email) => demoLogin(email);

  return (
    <AuthCtx.Provider value={{ user, login, demoLogin, acceptToken, logout, switchUser, loading }}>
      {children}
    </AuthCtx.Provider>
  );
}

export const useAuth = () => useContext(AuthCtx);
