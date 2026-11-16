import React from "react";
import { Link } from "react-router-dom";
import { PageHeader, PrimaryButton } from "@/components/Atoms";
import { HubCard } from "@/components/kit";
import {
  Upload, Database, Users, ShieldCheck, FileText, Activity, ListTree, Building2,
} from "lucide-react";

const PRIMARY = [
  {
    title: "Excel Data Ingestion",
    blurb: "Upload Main / Partywise / PPT, validate mappings, review DQ samples, and commit the live pack.",
    to: "/config/data-ingestion",
    icon: Upload,
    cta: "Open ingestion →",
  },
  {
    title: "DQ Exceptions",
    blurb: "Clear critical data-quality findings before control runs and agent writes continue.",
    to: "/dq/exceptions",
    icon: ShieldCheck,
    cta: "Review DQ →",
  },
];

const MASTERS = [
  {
    title: "Entity Master",
    blurb: "Canonical SPV / entity codes used for mapping and exposure roll-ups.",
    to: "/config/entities",
    icon: Database,
    cta: "Entity master →",
  },
  {
    title: "Party Master",
    blurb: "Party directory backing the register and control population.",
    to: "/config/parties",
    icon: Users,
    cta: "Party master →",
  },
  {
    title: "Invoice Extract",
    blurb: "Upload invoices, extract fields, and confirm mappings for recon.",
    to: "/invoices",
    icon: FileText,
    cta: "Invoice extract →",
  },
  {
    title: "Payment Recon",
    blurb: "Match payments to invoices with HITL approve / reject — no silent ERP post.",
    to: "/recon",
    icon: Activity,
    cta: "Payment recon →",
  },
  {
    title: "Ageing Control Tower",
    blurb: "Validate bucket totals after a fresh commit against the uploaded pack.",
    to: "/ageing",
    icon: ListTree,
    cta: "Ageing tower →",
  },
  {
    title: "Entity Exposure",
    blurb: "Confirm entity roll-ups after mapping and commit.",
    to: "/entities",
    icon: Building2,
    cta: "Entity exposure →",
  },
];

export default function DataMappingHub() {
  return (
    <div data-testid="data-mapping-hub" className="space-y-8 fade-up">
      <PageHeader
        eyebrow="Data Upload & Agentic Mapping"
        title="Ingest · Map · Validate"
        subtitle="Upload ageing packs, map columns, clear DQ, then confirm masters before the book goes live."
        right={
          <PrimaryButton as={Link} to="/config/data-ingestion" data-testid="data-hub-cta-ingest">
            <Upload size={12} /> Start Excel upload
          </PrimaryButton>
        }
      />

      <section className="space-y-4">
        <div className="eyebrow">Primary path</div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {PRIMARY.map((item) => (
            <HubCard
              key={item.to}
              {...item}
              primary
              testId={`data-hub-card-${item.to.replace(/\//g, "-")}`}
            />
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <div className="eyebrow">Masters & validation</div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {MASTERS.map((item) => (
            <HubCard
              key={item.to}
              {...item}
              testId={`data-hub-card-${item.to.replace(/\//g, "-")}`}
            />
          ))}
        </div>
      </section>
    </div>
  );
}
