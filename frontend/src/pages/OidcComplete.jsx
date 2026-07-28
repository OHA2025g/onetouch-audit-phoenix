import React, { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

/**
 * Landing after Keycloak → backend callback.
 * Fragment: #token=<app JWT>
 */
export default function OidcComplete() {
  const nav = useNavigate();
  const { acceptToken } = useAuth();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const hash = (window.location.hash || "").replace(/^#/, "");
      const params = new URLSearchParams(hash);
      const token = params.get("token") || "";
      if (!token) {
        nav("/login?oidc=missing_token", { replace: true });
        return;
      }
      try {
        await acceptToken(token);
        if (!cancelled) {
          window.history.replaceState(null, "", "/auth/oidc/complete");
          nav("/workspace", { replace: true });
        }
      } catch {
        if (!cancelled) nav("/login?oidc=session_failed", { replace: true });
      }
    })();
    return () => { cancelled = true; };
  }, [acceptToken, nav]);

  return (
    <div className="min-h-screen bg-grid flex items-center justify-center">
      <div className="mono text-[11px] uppercase tracking-wider text-muted-foreground">
        Completing SSO sign-in…
      </div>
    </div>
  );
}
