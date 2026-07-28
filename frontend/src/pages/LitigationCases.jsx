import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader } from "@/components/Atoms";
import { RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";

export default function LitigationCases() {
  const [status, setStatus] = useState("");
  const [items, setItems] = useState([]);
  const [hearings, setHearings] = useState([]);
  const [counts, setCounts] = useState({});
  const [busy, setBusy] = useState(false);
  const [detail, setDetail] = useState(null);
  const [eventNote, setEventNote] = useState("");
  const [docName, setDocName] = useState("");

  const load = () => {
    const params = { limit: 200 };
    if (status) params.status = status;
    api.get("/litigation", { params }).then((r) => {
      setItems(r.data.items || []);
      setCounts(r.data.counts || {});
      setHearings(r.data.hearings_7d || []);
    }).catch(() => { setItems([]); setCounts({}); setHearings([]); });
  };

  useEffect(() => {
    load();
  }, [status]);

  const promote = async () => {
    setBusy(true);
    try {
      const r = await api.post("/litigation/promote", null, { params: { limit: 40 } });
      toast.success(`Promoted ${r.data.total} litigation cases`);
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Promote failed");
    } finally {
      setBusy(false);
    }
  };

  const openDetail = async (id) => {
    try {
      const r = await api.get(`/litigation/${id}`);
      setDetail(r.data.case);
    } catch (e) {
      toast.error(e.response?.data?.detail || "Load failed");
    }
  };

  const activate = async () => {
    if (!detail) return;
    try {
      const r = await api.post(`/litigation/${detail.id}/activate`);
      setDetail(r.data.case);
      if (r.data.warning) toast.message(r.data.warning);
      else toast.success("Case activated");
      load();
    } catch (e) {
      toast.error(e.response?.data?.detail || "Activate failed");
    }
  };

  const addEvent = async () => {
    if (!detail || !eventNote.trim()) return;
    try {
      const r = await api.post(`/litigation/${detail.id}/events`, { event: "note", note: eventNote.trim() });
      setDetail(r.data.case);
      setEventNote("");
      toast.success("Chronology updated");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Event failed");
    }
  };

  const addDoc = async () => {
    if (!detail || !docName.trim()) return;
    try {
      const r = await api.post(`/litigation/${detail.id}/documents`, { name: docName.trim(), doc_type: "Pleadings" });
      setDetail(r.data.case);
      setDocName("");
      toast.success("Document metadata added");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Doc failed");
    }
  };

  return (
    <div data-testid="litigation-cases-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 3 · Specialised resolution"
        title="Litigation cases"
        right={
          <div className="flex gap-2">
            <Link to="/litigation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Keyword view
            </Link>
            <Link to="/agents?agent=litigation_mgmt&section=remediation" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={promote}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Promoting…" : "Promote from keywords"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Chronology + document metadata with hearing alerts (≤7 days). Legal notices and filings stay HITL - no autonomous send.
      </p>

      {!!hearings.length && (
        <Card className="p-4 border-amber-200 bg-amber-50" data-testid="hearings-alert">
          <div className="mono text-[10px] uppercase text-amber-800 mb-2">Hearings within 7 days ({hearings.length})</div>
          <ul className="text-sm space-y-1">
            {hearings.map((h) => (
              <li key={h.id}>
                <button type="button" className="hover:underline" onClick={() => openDetail(h.id)}>
                  {h.party} · {h.next_hearing} · {h.case_no}
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="flex flex-wrap gap-2 items-center">
        {["", "draft", "active", "closed"].map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => setStatus(s)}
            className={`mono text-[10px] uppercase px-3 py-1.5 border ${status === s ? "border-primary bg-primary/5" : "border-border"}`}
          >
            {s || "all"} {s ? `(${counts[s] ?? 0})` : ""}
          </button>
        ))}
        <button type="button" onClick={load} className="mono text-[10px] uppercase border border-border px-2 py-1.5 inline-flex items-center gap-1">
          <RefreshCw size={11} /> Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="overflow-hidden">
          <table className="tbl w-full">
            <thead>
              <tr>
                <th>ID</th>
                <th>Party</th>
                <th>Hearing</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((c) => (
                <tr key={c.id} className={detail?.id === c.id ? "bg-primary/5" : "cursor-pointer"} onClick={() => openDetail(c.id)}>
                  <td className="mono text-xs">{c.id}</td>
                  <td className="font-medium">{c.party}</td>
                  <td className="text-xs">{c.next_hearing || "-"}</td>
                  <td className="mono text-[10px] uppercase">{c.status}</td>
                </tr>
              ))}
              {!items.length && (
                <tr>
                  <td colSpan={4} className="text-sm text-muted-foreground p-4">No structured cases - promote from keyword legal list.</td>
                </tr>
              )}
            </tbody>
          </table>
        </Card>

        <Card className="p-4 space-y-3">
          {!detail ? (
            <p className="text-sm text-muted-foreground">Select a case for chronology and documents.</p>
          ) : (
            <>
              <div>
                <div className="font-medium">{detail.party}</div>
                <div className="mono text-[10px] uppercase text-muted-foreground">
                  {detail.id} · {detail.case_no} · {detail.court}
                </div>
                {detail.exposure_snapshot && (
                  <div className="text-xs text-muted-foreground mt-1">
                    Snap NAP {fmtINR(detail.exposure_snapshot.net_after_provision)}
                  </div>
                )}
              </div>
              {detail.status === "draft" && (
                <button type="button" onClick={activate} className="mono text-[11px] uppercase border px-3 py-2">
                  Activate case
                </button>
              )}
              <div>
                <div className="mono text-[10px] uppercase text-muted-foreground mb-1">Chronology</div>
                <ul className="text-xs space-y-1 max-h-32 overflow-auto mb-2">
                  {(detail.chronology || []).map((ev, i) => (
                    <li key={`${ev.at}-${i}`}>
                      {ev.at?.slice(0, 10)} · {ev.event}: {ev.note}
                    </li>
                  ))}
                </ul>
                <div className="flex gap-2">
                  <input
                    className="border px-2 py-1 text-sm flex-1"
                    placeholder="Event note"
                    value={eventNote}
                    onChange={(e) => setEventNote(e.target.value)}
                  />
                  <button type="button" onClick={addEvent} className="mono text-[10px] uppercase border px-2">
                    Add
                  </button>
                </div>
              </div>
              <div>
                <div className="mono text-[10px] uppercase text-muted-foreground mb-1">Documents</div>
                <ul className="text-xs space-y-1 mb-2">
                  {(detail.documents || []).map((d) => (
                    <li key={d.id}>{d.name} · {d.doc_type}</li>
                  ))}
                  {!detail.documents?.length && <li className="text-muted-foreground">None yet</li>}
                </ul>
                <div className="flex gap-2">
                  <input
                    className="border px-2 py-1 text-sm flex-1"
                    placeholder="Document name"
                    value={docName}
                    onChange={(e) => setDocName(e.target.value)}
                  />
                  <button type="button" onClick={addDoc} className="mono text-[10px] uppercase border px-2">
                    Add
                  </button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
