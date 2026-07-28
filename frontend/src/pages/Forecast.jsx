import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, fmtINR } from "@/lib/api";
import { Card, SectionHeader, KpiTile } from "@/components/Atoms";
import { Loading, LoadError } from "@/components/Loading";
import { Sparkles, RefreshCw } from "lucide-react";
import { toast } from "sonner";

export default function Forecast() {
  const [forecast, setForecast] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [backtest, setBacktest] = useState(null);

  const load = () => {
    setError(null);
    api
      .get("/forecasts/latest")
      .then((r) => setForecast(r.data.forecast))
      .catch((e) => {
        setError(e.response?.data?.detail || "Unable to load forecast");
        setForecast(null);
      });
    api.get("/forecasts/backtest").then((r) => setBacktest(r.data)).catch(() => setBacktest(null));
  };

  useEffect(() => {
    load();
  }, []);

  const run = async () => {
    setBusy(true);
    try {
      const r = await api.post("/forecasts/run", {});
      setForecast(r.data.forecast);
      toast.success("Forecast scenarios generated");
    } catch (e) {
      toast.error(e.response?.data?.detail || "Forecast failed");
      setError(e.response?.data?.detail);
    } finally {
      setBusy(false);
    }
  };

  if (forecast === null && !error) return <Loading />;

  const scenarios = forecast?.scenarios || [];

  return (
    <div data-testid="forecast-page" className="space-y-5 fade-up">
      <SectionHeader
        eyebrow="Phase 4 · Predictive"
        title="Cash Recovery Forecast"
        right={
          <div className="flex gap-2">
            <Link to="/agents?agent=forecast&section=reporting" className="mono text-[11px] uppercase border border-border px-3 py-2">
              Agent
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={run}
              className="mono text-[11px] uppercase bg-primary text-primary-foreground px-3 py-2 inline-flex items-center gap-1"
            >
              <Sparkles size={12} /> {busy ? "Running…" : "Run scenarios"}
            </button>
          </div>
        }
      />

      <p className="text-sm text-muted-foreground max-w-3xl">
        Rules-based best / base / downside from ageing recovery curves × net OS. Backtest uses ≥12 months of
        recovery actuals (demo synthetic until ERP replaces them).
      </p>

      {error && !forecast && (
        <Card className="p-4 text-sm text-amber-800 bg-amber-50 border-amber-200">{error}</Card>
      )}

      {forecast && (
        <>
          <div className="mono text-[10px] uppercase text-muted-foreground flex items-center gap-2">
            {forecast.id} · {forecast.method} · as_of {forecast.as_of}
            <button type="button" onClick={load} className="inline-flex items-center gap-1 border px-2 py-0.5">
              <RefreshCw size={10} /> Refresh
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {scenarios.map((s) => (
              <KpiTile
                key={s.name}
                tone={s.name === "downside" ? "crit" : s.name === "best" ? "info" : "warn"}
                label={`${s.name} (×${s.scalar})`}
                value={fmtINR(s.expected_cash)}
              />
            ))}
          </div>
          <Card className="p-4 text-xs text-muted-foreground" data-testid="forecast-backtest">
            <div className="mono text-[10px] uppercase text-muted-foreground mb-1">Backtest</div>
            {backtest ? (
              <div className="space-y-2">
                <p>
                  Status <span className="font-medium">{backtest.status}</span>
                  {" · "}
                  {backtest.months_available}/{backtest.months_required} months. {backtest.message}
                </p>
                {backtest.metrics && (
                  <div className="grid grid-cols-3 gap-2">
                    <KpiTile tone="info" label="MAPE" value={`${backtest.metrics.mape_pct}%`} />
                    <KpiTile tone="warn" label="MAE" value={fmtINR(backtest.metrics.mae)} />
                    <KpiTile tone="ink" label="Bias" value={fmtINR(backtest.metrics.bias)} />
                  </div>
                )}
              </div>
            ) : (
              <p>{forecast.backtest_note}</p>
            )}
          </Card>
          <Card className="overflow-hidden">
            <div className="mono text-[10px] uppercase text-muted-foreground p-3 border-b">Top components (base)</div>
            <table className="tbl w-full">
              <thead>
                <tr>
                  <th>Party</th>
                  <th>Curve</th>
                  <th>Net OS</th>
                  <th>Rate</th>
                  <th>Base expected</th>
                </tr>
              </thead>
              <tbody>
                {(forecast.top_components || []).map((c) => (
                  <tr key={c.party_id}>
                    <td className="font-medium">{c.party}</td>
                    <td className="text-xs">{c.curve_key}</td>
                    <td className="text-right">{fmtINR(c.net_os)}</td>
                    <td className="text-right">{((c.recovery_rate || 0) * 100).toFixed(0)}%</td>
                    <td className="text-right">{fmtINR(c.base_expected)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </>
      )}
    </div>
  );
}
