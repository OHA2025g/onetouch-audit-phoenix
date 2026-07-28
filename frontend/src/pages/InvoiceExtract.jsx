import React, { useEffect, useState, useRef } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader, KpiTile, EmptyState } from "@/components/Atoms";
import { toast } from "sonner";
import { RefreshCw, Upload, Check, X, ExternalLink } from "lucide-react";

const FIELD_LABELS = [
  ["invoice_number", "Invoice number"],
  ["invoice_date", "Invoice date"],
  ["due_date", "Due date"],
  ["customer_tenant", "Customer / tenant"],
  ["vendor_or_issuer", "Vendor / issuer"],
  ["entity_hint", "Entity"],
  ["mall_or_property", "Mall / property"],
  ["currency", "Currency"],
  ["subtotal", "Subtotal"],
  ["tax_gst", "Tax / GST"],
  ["total_amount", "Total amount"],
  ["payment_terms", "Payment terms"],
  ["bank_refs", "Bank refs"],
  ["confidence_overall", "Confidence"],
];

export default function InvoiceExtract() {
  const [status, setStatus] = useState(null);
  const [items, setItems] = useState([]);
  const [selected, setSelected] = useState(null);
  const [fields, setFields] = useState({});
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  const load = async () => {
    try {
      const st = await api.get("/invoices/status");
      setStatus(st.data);
      if (st.data?.enabled) {
        const list = await api.get("/invoices/extracts", { params: { limit: 40 } });
        setItems(list.data.items || []);
      }
    } catch {
      setStatus({ enabled: false, status: "blocked", detail: "Invoice extract API unavailable" });
    }
  };

  useEffect(() => {
    load();
  }, []);

  const select = (item) => {
    setSelected(item);
    setFields({ ...(item.fields || {}) });
  };

  const onUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const r = await api.post("/invoices/extract", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      toast.success(`Extracted via ${r.data.extract?.extract_source || "model"}`);
      select(r.data.extract);
      await load();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Extract failed");
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const setField = (key, value) => {
    setFields((prev) => ({ ...prev, [key]: value }));
  };

  const confirm = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      const payload = { ...fields };
      for (const k of ["subtotal", "tax_gst", "total_amount", "confidence_overall"]) {
        if (payload[k] !== "" && payload[k] != null) {
          const n = Number(payload[k]);
          if (!Number.isNaN(n)) payload[k] = n;
        }
      }
      const r = await api.post(`/invoices/extracts/${selected.id}/confirm`, { fields: payload });
      toast.success(`Confirmed → ${r.data.invoice?.invoice_no} in recon queue`);
      setSelected(r.data.extract);
      await load();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Confirm failed");
    } finally {
      setBusy(false);
    }
  };

  const reject = async () => {
    if (!selected) return;
    setBusy(true);
    try {
      await api.post(`/invoices/extracts/${selected.id}/reject`, { reason: "Analyst rejected" });
      toast.success("Rejected");
      setSelected(null);
      setFields({});
      await load();
    } catch (err) {
      toast.error(err.response?.data?.detail || "Reject failed");
    } finally {
      setBusy(false);
    }
  };

  const enabled = !!status?.enabled;
  const counts = status?.counts || {};

  return (
    <div data-testid="invoice-extract-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow={enabled ? "Phase 4 · Invoice agent" : "Blocked · Feature flag"}
        title="Invoice Extract"
        right={
          enabled ? (
            <div className="flex gap-2">
              <button type="button" onClick={load} className="mono text-[11px] uppercase border px-3 py-2 inline-flex items-center gap-1">
                <RefreshCw size={12} /> Refresh
              </button>
              <label className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1 cursor-pointer">
                <Upload size={12} /> {busy ? "Working…" : "Upload invoice"}
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,image/png,image/jpeg,image/webp,text/plain"
                  className="hidden"
                  disabled={busy}
                  onChange={onUpload}
                />
              </label>
            </div>
          ) : null
        }
      />

      <Card className="p-5 space-y-2 max-w-3xl">
        <div className="mono text-[10px] uppercase text-muted-foreground">
          Status · {status?.status || "…"}
        </div>
        <p className="text-sm text-foreground/80">{status?.detail}</p>
        {!enabled && (
          <p className="text-sm text-muted-foreground">
            Enable with <span className="mono text-xs">OTA_FF_DOMAIN_INVOICE_EXTRACT=true</span>.
          </p>
        )}
        <div className="flex gap-2 flex-wrap pt-1">
          <Link to="/recon" className="mono text-[11px] uppercase border px-3 py-2 inline-flex items-center gap-1">
            Payment Recon <ExternalLink size={11} />
          </Link>
          <Link to="/workflow" className="mono text-[11px] uppercase border px-3 py-2">
            ← Workflow hub
          </Link>
        </div>
      </Card>

      {enabled && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
            <KpiTile tone="info" label="Extracts" value={counts.extracts ?? items.length} />
            <KpiTile tone="warn" label="Pending HITL" value={counts.pending ?? 0} />
            <KpiTile tone="good" label="Selected" value={selected ? 1 : 0} />
          </div>

          <div className="grid lg:grid-cols-2 gap-4">
            <Card className="overflow-hidden" data-testid="invoice-extract-list">
              <div className="mono text-[10px] uppercase text-muted-foreground p-3 border-b">Recent extracts</div>
              <table className="tbl w-full">
                <thead>
                  <tr>
                    <th>File</th>
                    <th>Status</th>
                    <th>Total</th>
                  </tr>
                </thead>
                <tbody>
                  {items.length === 0 && (
                    <tr>
                      <td colSpan={3} className="p-0">
                        <EmptyState
                          title="No extracts yet"
                          hint="Upload a PDF or image invoice to start HITL field review."
                          actionLabel="Choose file"
                          action={() => fileRef.current?.click()}
                          className="py-8"
                        />
                      </td>
                    </tr>
                  )}
                  {items.map((e) => (
                    <tr
                      key={e.id}
                      className={`cursor-pointer ${selected?.id === e.id ? "bg-secondary/60" : ""}`}
                      onClick={() => select(e)}
                    >
                      <td>
                        <div className="font-medium text-sm">{e.filename}</div>
                        <div className="text-xs text-muted-foreground mono">{e.id} · {e.extract_source}</div>
                      </td>
                      <td className="mono text-xs">{e.status}</td>
                      <td className="tabular-nums text-sm">
                        {e.fields?.total_amount != null ? fmtINR(e.fields.total_amount) : "-"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>

            <Card className="p-4 space-y-3" data-testid="invoice-extract-form">
              <div className="mono text-[10px] uppercase text-muted-foreground">HITL field review</div>
              {!selected && (
                <p className="text-sm text-muted-foreground">Select an extract or upload a new invoice.</p>
              )}
              {selected && (
                <>
                  <div className="text-xs text-muted-foreground">
                    {selected.id} · {selected.status} · confidence{" "}
                    {fields.confidence_overall ?? selected.fields?.confidence_overall ?? "-"}
                  </div>
                  <div className="grid gap-2 max-h-[420px] overflow-y-auto pr-1">
                    {FIELD_LABELS.map(([key, label]) => (
                      <label key={key} className="block text-xs">
                        <span className="mono text-[10px] uppercase text-muted-foreground">{label}</span>
                        <input
                          className="mt-0.5 w-full border border-border px-2 py-1.5 text-sm"
                          value={fields[key] ?? ""}
                          disabled={selected.status !== "extracted"}
                          onChange={(ev) => setField(key, ev.target.value)}
                        />
                      </label>
                    ))}
                  </div>
                  {selected.status === "extracted" && (
                    <div className="flex gap-2 pt-1">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={confirm}
                        className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
                      >
                        <Check size={12} /> Confirm → Recon
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={reject}
                        className="mono text-[11px] uppercase border px-3 py-2 inline-flex items-center gap-1"
                      >
                        <X size={12} /> Reject
                      </button>
                    </div>
                  )}
                  {selected.status === "confirmed" && selected.recon_invoice_id && (
                    <Link to="/recon" className="inline-block mono text-[11px] uppercase border px-3 py-2">
                      Open in Payment Recon ({selected.recon_invoice_id})
                    </Link>
                  )}
                </>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
