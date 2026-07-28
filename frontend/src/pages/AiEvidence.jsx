import React, { useState } from "react";
import { Link } from "react-router-dom";
import { SectionHeader, Card, CardHeader } from "@/components/Atoms";
import { api } from "@/lib/api";
import { Sparkles, Upload, Bot } from "lucide-react";
import { toast } from "sonner";

export default function AiEvidence() {
  const [doc, setDoc] = useState({ name: "Reliance_Recon_Sheet_Oct25.pdf", doc_type: "Ledger reconciliation", note: "Reconciled balance with Reliance Projects" });
  const [out, setOut] = useState(null);
  const [loading, setLoading] = useState(false);
  const [agentRun, setAgentRun] = useState(null);

  const run = async () => {
    setLoading(true);
    try {
      const { data: tasks } = await api.get("/tasks?status=Open&limit=1");
      if (!tasks.items.length) return toast.error("No tasks");
      const task = tasks.items[0];
      const { data: ev } = await api.post(`/tasks/${task.id}/evidence`, doc);
      const { data: r } = await api.post(`/evidence/${ev.evidence.id}/ai-review`);
      setOut(r.evidence);
    } catch { toast.error("AI failed"); } setLoading(false);
  };

  const runPackAgent = async () => {
    setLoading(true);
    try {
      const { data: tasks } = await api.get("/tasks?evidence=pending&limit=1");
      const tid = tasks.items?.[0]?.id;
      const { data } = await api.post("/agents/run", {
        agent: "evidence",
        goal: "Evidence pack review",
        params: tid ? { task_id: tid } : {},
      });
      setAgentRun(data.run);
      toast.success("Evidence pack agent complete");
    } catch { toast.error("Evidence agent failed"); }
    setLoading(false);
  };

  return (
    <div data-testid="ai-evidence-page" className="space-y-6 fade-up max-w-4xl">
      <SectionHeader
        eyebrow="AI · Mistral Large"
        title="AI Evidence Validation Playground"
        right={
          <div className="flex gap-2">
            <button onClick={runPackAgent} disabled={loading} className="mono text-[11px] uppercase border border-border px-3 py-2 flex items-center gap-1" data-testid="evidence-pack-agent">
              <Bot size={11}/> Pack agent
            </button>
            <Link to="/agents?agent=evidence" className="mono text-[11px] uppercase border border-border px-3 py-2">Workbench</Link>
          </div>
        }
      />
      {agentRun && (
        <Card className="p-5 space-y-2">
          <div className="text-sm font-medium">{agentRun.brief}</div>
          <ul className="list-disc pl-4 text-sm text-foreground/80">
            {(agentRun.insights || []).map((i) => <li key={i}>{i}</li>)}
          </ul>
          <div className="mono text-[10px] text-muted-foreground">
            {(agentRun.proposed_actions || []).length} proposed actions · approve in Workbench / Approval Queue
          </div>
        </Card>
      )}
      <Card className="p-5 space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <Field label="Document name"><input value={doc.name} onChange={e => setDoc({...doc, name: e.target.value})} className="w-full border border-border px-2 py-1.5 text-sm" data-testid="ai-ev-name"/></Field>
          <Field label="Document type">
            <select value={doc.doc_type} onChange={e => setDoc({...doc, doc_type: e.target.value})} className="w-full border border-border px-2 py-1.5 text-sm mono uppercase" data-testid="ai-ev-type">
              {["Legal notice","Case file","F&F working","Settlement approval","Ledger reconciliation","Email trail","Call log","Provision working","Waiver approval"].map(o => <option key={o}>{o}</option>)}
            </select>
          </Field>
        </div>
        <Field label="Note / claim"><textarea value={doc.note} onChange={e => setDoc({...doc, note: e.target.value})} rows={2} className="w-full border border-border px-2 py-1.5 text-sm"/></Field>
        <button onClick={run} disabled={loading} className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 hover:brightness-110 flex items-center gap-1" data-testid="ai-ev-run">
          <Sparkles size={11}/> {loading ? "Reviewing…" : "Run Mistral Review"}
        </button>
      </Card>
      {out && (
        <Card>
          <CardHeader eyebrow="AI Review" title={`Sufficiency Score: ${out.sufficiency_score}/100`}/>
          <div className="p-5 text-sm leading-relaxed">{out.ai_review}</div>
        </Card>
      )}
    </div>
  );
}
const Field = ({ label, children }) => <label className="block"><span className="eyebrow block mb-1">{label}</span>{children}</label>;
