import React from "react";
import { Link } from "react-router-dom";
import { Card, SectionHeader, SecondaryButton, PrimaryButton } from "@/components/Atoms";
import {
  Upload, Database, Users, ShieldCheck, FileText, Activity, ArrowRight, ListTree, Building2,
} from "lucide-react";

const LINKS = [
  {
    title: "Excel Data Ingestion",
    blurb: "Upload Main / Partywise / PPT, validate mappings, review DQ samples, and commit the live pack.",
    to: "/config/data-ingestion",
    icon: Upload,
    cta: "Open ingestion →",
    primary: true,
  },
  {
    title: "DQ Exceptions",
    blurb: "Clear critical data-quality findings before control runs and agent writes continue.",
    to: "/dq/exceptions",
    icon: ShieldCheck,
    cta: "Review DQ →",
  },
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
    <div data-testid="data-mapping-hub" className="space-y-6 fade-up">
      <SectionHeader
        eyebrow="Data Upload & Agentic Mapping"
        title="Ingest · Map · Validate"
        right={
          <PrimaryButton as={Link} to="/config/data-ingestion" data-testid="data-hub-cta-ingest">
            <Upload size={12} /> Start Excel upload
          </PrimaryButton>
        }
      />
      <p className="text-sm text-muted-foreground max-w-3xl leading-relaxed">
        Load ageing packs, map columns to the OneTouch schema, clear data-quality exceptions, and
        confirm entity / party masters before controls and reporting consume the book.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {LINKS.map((item) => {
          const Icon = item.icon;
          return (
            <Card
              key={item.to}
              className={`p-5 border-t-[3px] ${item.primary ? "border-t-info" : "border-t-border"}`}
              data-testid={`data-hub-card-${item.to.replace(/\//g, "-")}`}
            >
              <div className="flex items-start gap-3 mb-3">
                <span className="w-10 h-10 border border-border flex items-center justify-center text-info shrink-0">
                  <Icon size={18} strokeWidth={1.75} />
                </span>
                <div>
                  <div className="font-medium text-ink">{item.title}</div>
                  <p className="text-sm text-muted-foreground mt-1 leading-relaxed">{item.blurb}</p>
                </div>
              </div>
              <SecondaryButton as={Link} to={item.to} className="w-full justify-between">
                {item.cta} <ArrowRight size={12} />
              </SecondaryButton>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
