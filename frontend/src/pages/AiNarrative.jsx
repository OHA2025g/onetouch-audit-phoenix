import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function AiNarrativePage() {
  const [k, setK] = useState(null);
  const [n, setN] = useState("");
  const [memo, setMemo] = useState("");
  const [loadingN, setLoadingN] = useState(false);
  const [loadingM, setLoadingM] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    setError("");
    setK(null);
    api.get("/dashboard/cfo")
      .then((r) => setK(r.data.kpis))
      .catch(() => setError("Failed to load metrics - sign in again if session expired"));
  };

  useEffect(() => { load(); }, []);

  const gen = async () => {
    setLoadingN(true);
    try {
      const { data } = await api.post("/ai/narrative", {
        context: "CFO Command Center",
        metrics: k,
        use_llm: true,
      });
      const ins = data.insights;
      if (ins?.key_findings?.length) {
        const bullets = ins.key_findings.map((f) =>
          typeof f === "string" ? f : f.detail || f.title || ""
        );
        setN([ins.headline, "", ...bullets.map((b) => `• ${b}`)].join("\n"));
      } else {
        setN(data.narrative);
      }
    } catch {
      toast.error("Failed");
    }
    setLoadingN(false);
  };

  const draft = async () => {
    setLoadingM(true);
    try {
      const { data } = await api.post("/ai/cfo-memo", k);
      setMemo(data.memo);
    } catch {
      toast.error("Failed");
    }
    setLoadingM(false);
  };

  if (error) return <LoadError message={error} onRetry={load} />;
  if (!k) return <Loading />;

  return (
    <div data-testid="ai-narrative-page" className="space-y-8 fade-up max-w-5xl">
      <SectionHeader eyebrow="Assurance AI · Mistral Large" title="AI Narrative & Memo Studio" />

      <Card>
        <CardHeader
          eyebrow="Executive Narrative"
          title="CFO Narrative"
          right={
            <button
              onClick={gen}
              disabled={loadingN}
              className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary disabled:opacity-50 flex items-center gap-1"
              data-testid="ai-gen-narrative"
            >
              <Sparkles size={11} /> {loadingN ? "Generating…" : "Generate"}
            </button>
          }
        />
        <div className="p-6 leading-relaxed whitespace-pre-wrap min-h-[120px]">
          {n || (
            <span className="text-muted-foreground mono text-xs uppercase">
              Press generate to compose a 3-4 sentence executive narrative.
            </span>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader
          eyebrow="Audit Committee Memo"
          title="Formal Board Memo"
          right={
            <button
              onClick={draft}
              disabled={loadingM}
              className="mono text-[10px] uppercase border border-border px-2 py-1.5 hover:border-primary disabled:opacity-50 flex items-center gap-1"
              data-testid="ai-gen-memo"
            >
              <Sparkles size={11} /> {loadingM ? "Drafting…" : "Draft"}
            </button>
          }
        />
        <div className="p-6 leading-relaxed whitespace-pre-wrap min-h-[200px]">
          {memo || (
            <span className="text-muted-foreground mono text-xs uppercase">
              Press draft to compose a 4-5 paragraph audit committee memo.
            </span>
          )}
        </div>
      </Card>
    </div>
  );
}
