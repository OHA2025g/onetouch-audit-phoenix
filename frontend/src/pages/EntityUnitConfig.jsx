import React, { useCallback, useEffect, useState } from "react";
import { api, apiErrorMessage } from "@/lib/api";
import { Card, CardHeader, SectionHeader, PrimaryButton, SecondaryButton } from "@/components/Atoms";
import { Loading } from "@/components/Loading";
import { toast } from "sonner";
import { Plus, Trash2, Save, RefreshCw } from "lucide-react";

export default function EntityUnitConfig() {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/config/entity-unit-map");
      setConfig(data);
    } catch (e) {
      toast.error(apiErrorMessage(e, "Failed to load entity↔unit map"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const updateMapping = (idx, patch) => {
    setConfig((prev) => {
      const mappings = [...(prev.mappings || [])];
      mappings[idx] = { ...mappings[idx], ...patch };
      return { ...prev, mappings };
    });
  };

  const setAliasesText = (idx, text) => {
    const aliases = String(text || "")
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    updateMapping(idx, { entity_aliases: aliases });
  };

  const addRow = () => {
    setConfig((prev) => ({
      ...prev,
      mappings: [...(prev.mappings || []), { unit: "", entity_aliases: [] }],
    }));
  };

  const removeRow = (idx) => {
    setConfig((prev) => ({
      ...prev,
      mappings: (prev.mappings || []).filter((_, i) => i !== idx),
    }));
  };

  const save = async () => {
    setSaving(true);
    try {
      const { data } = await api.put("/config/entity-unit-map", {
        version: config?.version,
        mappings: config?.mappings || [],
      });
      setConfig(data);
      toast.success("Entity↔unit mapping saved");
    } catch (e) {
      toast.error(apiErrorMessage(e, "Save failed"));
    } finally {
      setSaving(false);
    }
  };

  if (loading || !config) return <Loading />;

  return (
    <div className="space-y-6 fade-up" data-testid="entity-unit-config">
      <SectionHeader
        eyebrow="Configuration"
        title="Entity ↔ Business Unit Map"
        subtitle="Aliases used when consolidating Unique Observations by business unit (Retail, Hospitality, …)."
        right={
          <div className="flex flex-wrap gap-2">
            <SecondaryButton type="button" onClick={load}>
              <RefreshCw size={14} /> Refresh
            </SecondaryButton>
            <PrimaryButton type="button" disabled={saving} onClick={save}>
              <Save size={14} /> {saving ? "Saving…" : "Save"}
            </PrimaryButton>
          </div>
        }
      />

      <Card className="p-4 space-y-4">
        <CardHeader
          eyebrow={`v${config.version || 1}`}
          title="Unit mappings"
          right={
            <SecondaryButton type="button" onClick={addRow}>
              <Plus size={14} /> Add unit
            </SecondaryButton>
          }
        />
        <div className="space-y-4">
          {(config.mappings || []).map((row, idx) => (
            <div key={idx} className="border border-border p-3 grid grid-cols-1 md:grid-cols-[14rem_1fr_auto] gap-3">
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Business unit
                <input
                  className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm"
                  value={row.unit || ""}
                  onChange={(e) => updateMapping(idx, { unit: e.target.value })}
                  placeholder="e.g. Retail"
                />
              </label>
              <label className="text-[10px] mono uppercase text-muted-foreground">
                Entity aliases (one per line)
                <textarea
                  className="mt-1 w-full border border-border bg-background px-2 py-1.5 text-sm min-h-[5rem] font-mono"
                  value={(row.entity_aliases || []).join("\n")}
                  onChange={(e) => setAliasesText(idx, e.target.value)}
                  placeholder={"CMDCL\nPMCC\nClassic Mall…"}
                />
              </label>
              <div className="flex items-start">
                <SecondaryButton type="button" onClick={() => removeRow(idx)}>
                  <Trash2 size={14} />
                </SecondaryButton>
              </div>
            </div>
          ))}
          {!(config.mappings || []).length && (
            <p className="text-sm text-muted-foreground text-center py-6">No mappings yet — add a unit.</p>
          )}
        </div>
      </Card>
    </div>
  );
}
