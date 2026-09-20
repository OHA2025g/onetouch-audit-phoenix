import React from "react";
import { useNavigate } from "react-router-dom";
import { SectionHeader } from "@/components/Atoms";
import IaScopeSubmissionDashboard from "@/components/IaScopeSubmissionDashboard";

/**
 * Agentic AI Reporting → Data → IA Scope Data Requirement
 * Read-oriented view of the IA Scope data-submission dashboard.
 */
export default function IaScopeDataRequirement() {
  const nav = useNavigate();

  return (
    <div className="space-y-6 fade-up" data-testid="ia-scope-data-requirement-page">
      <SectionHeader
        eyebrow="Data"
        title="IA Scope Data Requirement"
        right={
          <button
            type="button"
            onClick={() => nav("/operations/ia-scope")}
            className="px-3 py-1.5 text-xs mono uppercase border border-border hover:bg-secondary/60"
          >
            Open operational pack
          </button>
        }
      />
      <IaScopeSubmissionDashboard
        eyebrow="Data requirement monitoring"
        title="Audit Scope submission status"
        openPackLabel="Open operational pack"
        emptyCtaLabel="Go to IA Scope Pack"
        onOpenPack={() => nav("/operations/ia-scope")}
        onOpenScope={() => nav("/operations/ia-scope")}
      />
    </div>
  );
}
