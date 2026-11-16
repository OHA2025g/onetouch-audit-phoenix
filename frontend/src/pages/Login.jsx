import React, { useEffect, useState } from "react";
import { useAuth } from "../lib/auth";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { PrimaryButton } from "../components/Atoms";

const QUICK = [
  { email: "cfo@onetouch.audit", role: "CFO", name: "Nilesh Gupta" },
  { email: "ia.head@onetouch.audit", role: "Group IA Head", name: "Kaushal Hemani" },
  { email: "dh.finance@onetouch.audit", role: "Department Head", name: "Arun Desai" },
  { email: "tl.collections@onetouch.audit", role: "Team Lead", name: "Sneha Iyer" },
  { email: "delegate1@onetouch.audit", role: "Delegate", name: "Karan Reddy" },
  { email: "audit.committee@onetouch.audit", role: "Audit Committee", name: "R. Subramanian" },
  { email: "ext.audit@onetouch.audit", role: "External Auditor", name: "Sanjay Gupta" },
  { email: "admin@onetouch.audit", role: "Admin", name: "System Admin" },
];

const DEMO_MODE = process.env.REACT_APP_DEMO_MODE === "1";

export default function Login() {
  const { login, demoLogin, loading } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("cfo@onetouch.audit");
  const [password, setPassword] = useState(DEMO_MODE ? "demo123" : "");
  const [err, setErr] = useState("");
  const [demoEnabled, setDemoEnabled] = useState(DEMO_MODE);
  const [oidcEnabled, setOidcEnabled] = useState(false);

  useEffect(() => {
    api.get("/auth/demo-config").then((r) => setDemoEnabled(!!r.data?.demo_mode)).catch(() => {});
    api.get("/auth/oidc/config").then((r) => setOidcEnabled(!!r.data?.oidc_enabled)).catch(() => {});
  }, []);

  const submit = async (e) => {
    e.preventDefault(); setErr("");
    try {
      await login(email, password);
      nav("/workspace");
    } catch { setErr("Invalid credentials."); }
  };

  return (
    <div className="min-h-screen bg-app flex">
      <div className="w-full max-w-[1200px] mx-auto grid grid-cols-1 lg:grid-cols-5 gap-0 self-center fade-up">
        <div className="lg:col-span-3 p-10 lg:p-16">
          <div className="font-serif-display text-2xl text-ink mb-8">OneTouch</div>
          <div className="mono text-[10px] uppercase tracking-[0.2em] text-accent flex items-center gap-1.5 mb-6">
            <span className="inline-block w-1.5 h-1.5 bg-accent rounded-full pulse-dot"/> ENTERPRISE · LIVE
          </div>
          <h1 className="font-serif-display text-[52px] sm:text-[64px] leading-[0.95] tracking-tight text-ink">
            Receivables<br/>Assurance &<br/><span className="text-primary">Action</span> Command.
          </h1>
          <p className="text-muted-foreground mt-6 max-w-md text-[15px] leading-relaxed">
            CFO-grade exposure control tower. Continuous control testing, exception routing, SLA-bound remediation, AI evidence review and audit committee reporting - one workspace.
          </p>
          <div className="mt-10 grid grid-cols-3 gap-6 max-w-md">
            <Stat label="Assurance scope" value="Receivables"/>
            <Stat label="Control mode" value="Continuous"/>
            <Stat label="Action posture" value="HITL"/>
          </div>
        </div>
        <div className="lg:col-span-2 p-10 lg:p-12 bg-card border-l border-border shadow-sm">
          <div className="eyebrow mb-2">Sign in</div>
          <h2 className="text-2xl font-medium tracking-tight mb-6 text-ink">Access the platform</h2>
          <form onSubmit={submit} className="space-y-4" data-testid="login-form">
            <Field label="Work email">
              <input data-testid="login-email" value={email} onChange={e => setEmail(e.target.value)} className="w-full border border-border bg-background px-3 py-2.5 text-sm focus:border-primary outline-none transition-colors"/>
            </Field>
            <Field label="Password">
              <input data-testid="login-password" type="password" value={password} onChange={e => setPassword(e.target.value)} className="w-full border border-border bg-background px-3 py-2.5 text-sm focus:border-primary outline-none transition-colors"/>
            </Field>
            {err && <div className="mono text-[11px] text-crit uppercase">{err}</div>}
            <PrimaryButton data-testid="login-submit" disabled={loading} type="submit" className="w-full py-2.5">
              {loading ? "Signing in…" : "Sign in →"}
            </PrimaryButton>
          </form>
          {oidcEnabled && (
            <div className="mt-4">
              <div className="flex items-center gap-2 my-3">
                <div className="flex-1 h-px bg-border" />
                <span className="mono text-[10px] uppercase text-muted-foreground">or</span>
                <div className="flex-1 h-px bg-border" />
              </div>
              <a
                href="/api/auth/oidc/login"
                data-testid="login-sso"
                className="block w-full text-center border border-border hover:border-primary hover:bg-secondary/50 text-sm py-2.5 mono uppercase tracking-wider transition-colors"
              >
                Sign in with SSO
              </a>
              <div className="mono text-[10px] text-muted-foreground mt-2 uppercase">Keycloak OIDC · staging</div>
            </div>
          )}
          {demoEnabled && (
            <>
              <div className="eyebrow mt-8 mb-2">Quick demo access</div>
              <div className="grid grid-cols-2 gap-1.5">
                {QUICK.map(q => (
                  <button
                    key={q.email}
                    data-testid={`quick-login-${q.role.replace(/\s+/g, '-').toLowerCase()}`}
                    onClick={async () => { await demoLogin(q.email); nav("/workspace"); }}
                    className="text-left border border-border bg-background px-3 py-2 hover:border-primary/50 hover:bg-secondary/40 transition-colors"
                  >
                    <div className="mono text-[10px] uppercase text-muted-foreground">{q.role}</div>
                    <div className="text-xs mt-0.5 text-ink">{q.name}</div>
                  </button>
                ))}
              </div>
              <div className="mono text-[10px] text-muted-foreground mt-6 uppercase">Demo mode - passwordless quick roles</div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

const Field = ({ label, children }) => (
  <label className="block">
    <span className="eyebrow block mb-1">{label}</span>
    {children}
  </label>
);
const Stat = ({ label, value }) => (
  <div>
    <div className="eyebrow">{label}</div>
    <div className="font-serif-display text-2xl mt-1 text-ink">{value}</div>
  </div>
);
