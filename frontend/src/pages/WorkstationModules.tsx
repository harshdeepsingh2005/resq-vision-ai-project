import React, { useState } from "react";
import { AgentPipelineDiagram } from "../components/Charts";
import { ProvenanceBadge } from "../components/ProvenanceBadge";
import { api, type Incident, type SystemStatus } from "../services/api";

export const GeospatialModule: React.FC<{
  layers: Array<{ id: string; name: string; layer_type: string; crs: string; source_name: string; bbox: number[]; metadata: Record<string, unknown> }>;
  onRefresh: () => Promise<void>;
  onError: (m: string) => void;
}> = ({ layers, onRefresh, onError }) => {
  const [layerName, setLayerName] = useState("");
  const [busy, setBusy] = useState(false);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    try {
      await api.uploadGeospatialLayer(layerName || file.name, file);
      setLayerName("");
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Layer upload failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <h2 className="page-title">Geospatial Intelligence</h2>
      <p className="page-subtitle">
        Offline raster-first GIS &amp; vector layer inspector supporting GeoJSON, OGC GeoPackage (.gpkg), and GeoTIFF metadata without external tile servers.
      </p>

      <div className="split-pane">
        <div className="survey-panel">
          <h3 className="section-title">Local Layer Registry ({layers.length})</h3>
          {layers.length === 0 ? (
            <p style={{ color: "var(--color-ink-secondary)", margin: 0 }}>
              No local GeoJSON, GeoPackage, or GeoTIFF layers uploaded yet.
            </p>
          ) : (
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Layer</th>
                  <th>Type</th>
                  <th>CRS</th>
                  <th>BBox / Metadata</th>
                </tr>
              </thead>
              <tbody>
                {layers.map((l) => (
                  <tr key={l.id}>
                    <td><strong>{l.name}</strong></td>
                    <td className="mono">{l.layer_type}</td>
                    <td className="mono">{l.crs}</td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      {l.bbox.length === 4 ? `[${l.bbox.join(", ")}]` : JSON.stringify(l.metadata)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="survey-panel">
          <h3 className="section-title">Ingest Local Spatial Layer</h3>
          <div className="field-group">
            <label className="field-label" htmlFor="geo-name">Layer Name</label>
            <input id="geo-name" className="input" value={layerName} onChange={(e) => setLayerName(e.target.value)} placeholder="e.g. Assam River Basin GeoJSON" />
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="geo-file">Select .geojson, .gpkg, or .tif</label>
            <input id="geo-file" type="file" accept=".geojson,.json,.gpkg,.tif,.tiff" disabled={busy} onChange={handleUpload} />
          </div>
          <div className="advisory-pill" style={{ marginTop: 8 }}>
            Offline Mode: No external basemaps, geocoding, or routing APIs are called.
          </div>
        </div>
      </div>
    </div>
  );
};

export const VisionLabModule: React.FC<{
  datasets: Array<{ id: string; name: string; version: string; licence: string; modality: string; classes: string[]; status: string; notes: string }>;
  ml: {
    active_model: { name: string; version: string; weights_loaded: boolean; maturity_state: string; weights_digest: string; device: string };
    models: Array<{ id: string; name: string; version: string; weights_digest: string; maturity_state: string; dataset_version: string }>;
    training_runs: Array<{ id: string; model_name: string; status: string; metrics: Record<string, unknown> }>;
  } | null;
}> = ({ datasets, ml }) => {
  const [dsVerify, setDsVerify] = useState<Record<string, { stage: string; valid: boolean; total_samples?: number }>>({});
  const [ckptVerify, setCkptVerify] = useState<{ maturity_state: string; weights_digest?: string; test_metrics?: Record<string, unknown> } | null>(null);
  const [visionError, setVisionError] = useState<string | null>(null);

  return (
  <div>
    <h2 className="page-title">Vision Laboratory</h2>
    <p className="page-subtitle">
      Deep Learning for Computer Vision workspace. Tracks dataset readiness, U-Net maturity state, checkpoints, and segmentation metrics without fabricated numbers.
    </p>
    {visionError && (
      <div role="alert" style={{ marginBottom: 12, padding: "8px 12px", background: "var(--color-coral-tint)", border: "1px solid var(--color-coral)", borderRadius: 6, color: "var(--badge-danger-text)" }}>
        {visionError}
      </div>
    )}

    <div className="survey-grid-3" style={{ marginBottom: 16 }}>
      <div className="survey-panel">
        <div className="field-label">Active CV Model</div>
        <div className="mono" style={{ fontSize: 15, fontWeight: 700, marginTop: 4 }}>{ml?.active_model.name ?? "unet_flood_baseline"}</div>
        <div style={{ marginTop: 6 }}>
          <ProvenanceBadge value={ml?.active_model.maturity_state ?? "untrained"} />
        </div>
      </div>
      <div className="survey-panel">
        <div className="field-label">Inference Device</div>
        <div className="mono" style={{ fontSize: 15, fontWeight: 700, marginTop: 4 }}>{ml?.active_model.device ?? "cpu"}</div>
        <div className="mono" style={{ fontSize: 11, color: "var(--color-ink-secondary)", marginTop: 4 }}>
          digest: {ml?.active_model.weights_digest ?? "none"}
        </div>
      </div>
      <div className="survey-panel">
        <div className="field-label">Training Runs Recorded</div>
        <div className="mono" style={{ fontSize: 22, fontWeight: 700, marginTop: 4 }}>{ml?.training_runs.length ?? 0}</div>
        <button
          className="btn btn-secondary"
          style={{ height: 28, marginTop: 8 }}
          onClick={async () => {
            try {
              setVisionError(null);
              const res = await api.verifyCheckpoint();
              setCkptVerify(res);
            } catch (err) {
              setVisionError(err instanceof Error ? err.message : "Checkpoint verification failed.");
            }
          }}
        >
          Verify Checkpoint
        </button>
        {ckptVerify && (
          <div className="mono" style={{ fontSize: 11, marginTop: 6, color: "var(--color-cyan-bright)" }}>
            {ckptVerify.maturity_state} · {ckptVerify.weights_digest}
          </div>
        )}
      </div>
    </div>

    {ml?.training_runs && ml.training_runs.length > 0 && (
      <div className="survey-panel" style={{ marginBottom: 16 }}>
        <h3 className="section-title">Evaluated Training Runs</h3>
        {ml.training_runs.map((r) => (
          <div key={r.id} className="mono" style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>
            <strong>{r.model_name}</strong> [{r.status}] · mean_iou={String(r.metrics?.mean_iou ?? "N/A")} · mean_dice={String(r.metrics?.mean_dice ?? "N/A")} · flood_iou={String(r.metrics?.class_1_iou ?? "N/A")}
          </div>
        ))}
      </div>
    )}

    <div className="survey-panel" style={{ marginBottom: 16 }}>
      <h3 className="section-title">Dataset Catalogue</h3>
      <table className="survey-table">
        <thead>
          <tr>
            <th>Dataset</th>
            <th>Modality</th>
            <th>Licence</th>
            <th>Status</th>
            <th>Integrity Check</th>
            <th>Notes</th>
          </tr>
        </thead>
        <tbody>
          {datasets.map((d) => (
            <tr key={d.id}>
              <td><strong>{d.name}</strong> <span className="mono">({d.version})</span></td>
              <td className="mono">{d.modality}</td>
              <td>{d.licence}</td>
              <td><ProvenanceBadge value={dsVerify[d.id]?.stage ?? d.status} /></td>
              <td>
                <button
                  className="btn btn-secondary"
                  style={{ height: 26, padding: "2px 8px" }}
                  onClick={async () => {
                    try {
                      setVisionError(null);
                      const res = await api.verifyDataset(d.id);
                      setDsVerify((prev) => ({ ...prev, [d.id]: res }));
                    } catch (err) {
                      setVisionError(err instanceof Error ? err.message : "Dataset verification failed.");
                    }
                  }}
                >
                  Verify
                </button>
              </td>
              <td style={{ color: "var(--color-ink-secondary)" }}>{d.notes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
  );
};

export const AIWorkbenchModule: React.FC<{ system: SystemStatus | null }> = ({ system }) => {
  const [query, setQuery] = useState("flood access route verification");
  const [results, setResults] = useState<Array<{ source_id: string; chunk_id: string; title: string; section: string; text: string; score: number }>>([]);

  return (
    <div>
      <h2 className="page-title">AI Intelligence Workbench</h2>
      <p className="page-subtitle">
        Local Ollama LLM runtime status, installed model inventory, 8-agent LangGraph-style pipeline, and local RAG guidance search.
      </p>

      <div className="survey-grid-2" style={{ marginBottom: 16 }}>
        <div className="survey-panel">
          <h3 className="section-title">Local Ollama Runtime</h3>
          <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
            <ProvenanceBadge value={system?.ollama.reachable ? "connected" : "offline_or_unreachable"} />
            <span className="mono" style={{ fontSize: 11 }}>{system?.ollama.base_url}</span>
          </div>
          <div className="mono" style={{ fontSize: 12, color: "var(--color-ink-secondary)" }}>
            <div>configured_chat_model: {system?.ollama.configured_chat_model}</div>
            <div>configured_embed_model: {system?.ollama.configured_embed_model}</div>
            <div>installed_count: {system?.ollama.installed_models.length ?? 0}</div>
          </div>
        </div>

        <div className="survey-panel">
          <h3 className="section-title">8-Agent Execution Pipeline</h3>
          <AgentPipelineDiagram />
        </div>
      </div>

      <div className="survey-panel">
        <h3 className="section-title">RAG Guidance Search</h3>
        <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
          <input className="input" value={query} onChange={(e) => setQuery(e.target.value)} />
          <button
            className="btn btn-primary"
            onClick={async () => {
              const res = await api.searchGuidance(query);
              setResults(res.results);
            }}
          >
            Retrieve Passages
          </button>
        </div>
        {results.map((r) => (
          <div key={r.chunk_id} style={{ padding: 10, border: "1px solid var(--color-border)", borderRadius: 6, marginBottom: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
              <strong>{r.title} — {r.section}</strong>
              <span className="mono">{r.source_id} · score {r.score}</span>
            </div>
            <p style={{ margin: "4px 0 0", fontSize: 12.5 }}>{r.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
};

export const ResourceModule: React.FC<{
  resources: Array<{ id: string; name: string; resource_type: string; quantity_total: number; quantity_available: number; location_label: string; verified_at: string; status: string }>;
  onRefresh: () => Promise<void>;
  onError: (m: string) => void;
}> = ({ resources, onRefresh, onError }) => {
  const [name, setName] = useState("");
  const [rtype, setRtype] = useState("rescue_boat");
  const [qty, setQty] = useState("4");
  const [loc, setLoc] = useState("");
  const [status, setStatus] = useState<"verified" | "unverified">("unverified");

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createResource({
        name,
        resource_type: rtype,
        quantity_total: Number(qty),
        quantity_available: Number(qty),
        location_label: loc,
        latitude: null,
        longitude: null,
        status,
      });
      setName("");
      setLoc("");
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to add resource.");
    }
  };

  return (
    <div>
      <h2 className="page-title">Resource Intelligence</h2>
      <p className="page-subtitle">
        Track relief assets with explicit verification timestamps. Unverified resources are never claimed as operationally available.
      </p>

      <div className="split-pane">
        <div className="survey-panel">
          <h3 className="section-title">Inventory ({resources.length})</h3>
          {resources.length === 0 ? (
            <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No resource inventory recorded yet.</p>
          ) : (
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Type</th>
                  <th>Available / Total</th>
                  <th>Location</th>
                  <th>Status</th>
                  <th>Verified At</th>
                </tr>
              </thead>
              <tbody>
                {resources.map((r) => (
                  <tr key={r.id}>
                    <td><strong>{r.name}</strong></td>
                    <td className="mono">{r.resource_type}</td>
                    <td className="mono">{r.quantity_available} / {r.quantity_total}</td>
                    <td>{r.location_label}</td>
                    <td><ProvenanceBadge value={r.status} /></td>
                    <td className="mono" style={{ fontSize: 11 }}>{r.verified_at.slice(0, 19).replace("T", " ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <form className="survey-panel" onSubmit={handleAdd}>
          <h3 className="section-title">Register Resource</h3>
          <div className="field-group">
            <label className="field-label">Resource Name</label>
            <input className="input" required value={name} onChange={(e) => setName(e.target.value)} placeholder="District Boat Unit A" />
          </div>
          <div className="field-group">
            <label className="field-label">Type</label>
            <input className="input" required value={rtype} onChange={(e) => setRtype(e.target.value)} />
          </div>
          <div className="field-group">
            <label className="field-label">Available Quantity</label>
            <input className="input mono" type="number" min={0} value={qty} onChange={(e) => setQty(e.target.value)} />
          </div>
          <div className="field-group">
            <label className="field-label">Location Label</label>
            <input className="input" required value={loc} onChange={(e) => setLoc(e.target.value)} placeholder="Depot North" />
          </div>
          <div className="field-group">
            <label className="field-label">Verification Status</label>
            <select className="select" value={status} onChange={(e) => setStatus(e.target.value as "verified" | "unverified")}>
              <option value="unverified">unverified</option>
              <option value="verified">verified</option>
            </select>
          </div>
          <button className="btn btn-primary" type="submit">Add Resource</button>
        </form>
      </div>
    </div>
  );
};

export const ResearchLabModule: React.FC<{
  datasets: Array<{ id: string; name: string; version: string; licence: string; status: string }>;
  experiments: Array<{ id: string; title: string; hypothesis: string; status: string; notes: string; created_at: string }>;
  onRefresh: () => Promise<void>;
}> = ({ datasets, experiments, onRefresh }) => {
  const [title, setTitle] = useState("");
  const [hypothesis, setHypothesis] = useState("");

  return (
    <div>
      <h2 className="page-title">Research Laboratory</h2>
      <p className="page-subtitle">
        Reproducible experiment tracking, dataset licences, and academic evaluation records.
      </p>

      <div className="split-pane">
        <div className="survey-panel">
          <h3 className="section-title">Tracked Experiments ({experiments.length})</h3>
          {experiments.length === 0 ? (
            <p style={{ margin: 0, color: "var(--color-ink-secondary)" }}>No experiments logged yet.</p>
          ) : (
            <table className="survey-table">
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Hypothesis</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {experiments.map((e) => (
                  <tr key={e.id}>
                    <td><strong>{e.title}</strong></td>
                    <td>{e.hypothesis}</td>
                    <td><ProvenanceBadge value={e.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <h4 className="section-title" style={{ marginTop: 18 }}>Dataset Licences</h4>
          <div className="mono" style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>
            {datasets.map((d) => (
              <div key={d.id}>{d.name} ({d.version}): {d.licence} — [{d.status}]</div>
            ))}
          </div>
        </div>

        <form
          className="survey-panel"
          onSubmit={async (e) => {
            e.preventDefault();
            await api.createExperiment({ title, hypothesis, notes: "" });
            setTitle("");
            setHypothesis("");
            await onRefresh();
          }}
        >
          <h3 className="section-title">Log Experiment</h3>
          <div className="field-group">
            <label className="field-label">Experiment Title</label>
            <input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="E1: U-Net Sen1Floods11 Baseline" />
          </div>
          <div className="field-group">
            <label className="field-label">Hypothesis</label>
            <textarea className="textarea" value={hypothesis} onChange={(e) => setHypothesis(e.target.value)} placeholder="Event-aware split reduces spatial leakage..." />
          </div>
          <button className="btn btn-primary" type="submit">Create Experiment</button>
        </form>
      </div>
    </div>
  );
};

export const SystemAdminModule: React.FC<{
  system: SystemStatus | null;
  audits: Array<{ id: string; action: string; entity_type: string; entity_id: string; created_at: string }>;
  incidents: Incident[];
}> = ({ system, audits }) => (
  <div>
    <h2 className="page-title">System Administration</h2>
    <p className="page-subtitle">
      Hardware diagnostics, local Ollama model inventory, storage availability, and immutable audit history.
    </p>

    <div className="survey-grid-3" style={{ marginBottom: 16 }}>
      <div className="survey-panel">
        <h3 className="section-title">Hardware &amp; PyTorch</h3>
        <div className="mono" style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>
          <div>machine: {system?.hardware.machine ?? "..."}</div>
          <div>cpu_count: {system?.hardware.cpu_count ?? "..."}</div>
          <div>mps_available: {String(system?.hardware.mps_available ?? false)}</div>
          <div>disk_free_gb: {system?.hardware.disk_free_gb ?? "..."} GB</div>
        </div>
      </div>
      <div className="survey-panel">
        <h3 className="section-title">Installed Ollama Models</h3>
        {!system?.ollama.installed_models.length ? (
          <p style={{ margin: 0, fontSize: 12, color: "var(--color-ink-secondary)" }}>
            Ollama unreachable or no models listed.
          </p>
        ) : (
          <ul className="mono" style={{ margin: 0, paddingLeft: 16, fontSize: 11.5 }}>
            {system.ollama.installed_models.map((m) => (
              <li key={m.name}>{m.name}</li>
            ))}
          </ul>
        )}
      </div>
      <div className="survey-panel">
        <h3 className="section-title">Database Counts</h3>
        <div className="mono" style={{ fontSize: 11.5, color: "var(--color-ink-secondary)" }}>
          {system &&
            Object.entries(system.counts).map(([k, v]) => (
              <div key={k}>{k}: {v}</div>
            ))}
        </div>
      </div>
    </div>

    <div className="survey-panel">
      <h3 className="section-title">System Audit Log</h3>
      <table className="survey-table">
        <thead>
          <tr>
            <th>Action</th>
            <th>Entity</th>
            <th>Entity ID</th>
            <th>Timestamp (UTC)</th>
          </tr>
        </thead>
        <tbody>
          {audits.map((a) => (
            <tr key={a.id}>
              <td className="mono">{a.action}</td>
              <td className="mono">{a.entity_type}</td>
              <td className="mono" style={{ fontSize: 11 }}>{a.entity_id}</td>
              <td className="mono" style={{ fontSize: 11 }}>{a.created_at}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  </div>
);

