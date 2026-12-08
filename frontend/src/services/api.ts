export interface LocationInfo {
  label: string;
  latitude: number | null;
  longitude: number | null;
  verification_status: string;
}

export interface Incident {
  id: string;
  title: string;
  hazard_type: string;
  description: string;
  source_type: string;
  reported_at: string;
  location: LocationInfo;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface MediaItem {
  id: string;
  incident_id: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  width: number;
  height: number;
  metadata?: Record<string, unknown>;
  preview_url: string;
  created_at: string;
}

export interface CVAnalysis {
  id: string;
  incident_id: string;
  media_id: string;
  status: string;
  prediction: {
    model?: {
      name: string;
      version: string;
      weights_digest: string;
      weights_loaded: boolean;
      maturity_state?: string;
      dataset_provenance?: string;
    };
    runtime?: { device: string; duration_ms: number };
    predictions?: {
      classes: Array<{
        label: string;
        pixel_fraction: number;
        mean_score: number;
        confidence_summary: string;
      }>;
    };
    quality_flags?: string[];
    limitations?: string[];
  };
  overlay_url: string | null;
  duration_ms: number;
  reviews: Array<{ id: string; review_status: string; notes: string; created_at: string }>;
  created_at: string;
}

export interface AgentEventItem {
  id: string;
  node_name: string;
  event_type: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  source_ids: string[];
  duration_ms: number;
}

export interface AssessmentItem {
  id: string;
  incident_id: string;
  status: string;
  workflow_version: string;
  prompt_version: string;
  human_review_status: string;
  review_notes: string;
  result: {
    assessment?: {
      summary: string;
      evidence_items: Array<{
        claim: string;
        provenance: string;
        evidence_id: string;
        confidence_note: string;
      }>;
      uncertainties: string[];
      conflicts: string[];
      missing_information: string[];
    };
    impact_assessment?: {
      flood_extent_observations: Array<{ analysis_id: string; flood_pixel_fraction: number; maturity_state: string }>;
      intersecting_layers: Array<{ layer_id: string; name: string; crs: string }>;
      non_inferred_metrics_notice: string;
    };
    retrieved_guidance?: Array<{
      source_id: string;
      chunk_id: string;
      title: string;
      publisher: string;
      published_at: string;
      section: string;
      text: string;
      score: number;
      retrieval_method?: string;
    }>;
    geospatial_summary?: {
      status: string;
      reason?: string;
      crs?: string;
      distances_km?: Array<{ resource_name: string; straight_line_km: number; status?: string; note: string }>;
      intersecting_layers?: Array<{ layer_id: string; name: string; crs: string }>;
      limitations?: string[];
    };
    response_plan?: {
      options: Array<{
        title: string;
        purpose: string;
        priority: string;
        recommended_information_checks: string[];
        assumptions: string[];
        risks_and_limitations: string[];
      }>;
      prohibited_actions_not_taken: string[];
    };
    runtime_info?: {
      ollama_used: boolean;
      model_provider: string;
      configured_model?: string;
      offline_mode: boolean;
    };
  };
  events: AgentEventItem[];
  created_at: string;
}

export interface ReportItem {
  id: string;
  incident_id: string;
  assessment_id: string | null;
  version: number;
  status: string;
  download_url: string;
  content_markdown: string;
  approved_at: string | null;
  created_at: string;
}

export interface ClaimItem {
  id: string;
  claim_id: string;
  incident_id: string;
  assessment_id: string;
  claim_text: string;
  claim_category: string;
  source_references: string[];
  source_timestamps: string[];
  geographic_reference: string | null;
  evidence_type: string;
  verification_status: "VERIFIED" | "INFERRED" | "CONFLICTING" | "UNVERIFIED" | "UNKNOWN";
  uncertainty_note: string;
  reviewer_decision: "pending" | "approved" | "edited" | "rejected";
  reviewer_notes?: string;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  created_at?: string;
}

export interface IndiaStateItem {
  name: string;
  iso: string;
  shape_id: string;
  bbox: number[];
}

export interface IndiaContextResponse {
  status: string;
  method: string;
  crs: string;
  metric_crs?: string;
  in_india_admin: boolean;
  states: string[];
  districts: string[];
  nearby_rivers: Array<{ name: string; distance_km: number; intersects: boolean; source: string }>;
  nearby_settlements: Array<{ name: string; state_ref: string; distance_km: number; gazetteer_pop_max: number | null; source: string }>;
  limitations: string[];
}

export interface ResearchRunItem {
  id: string;
  benchmark_name: string;
  arm_name: string;
  ablation_flags: Record<string, unknown>;
  incident_id: string | null;
  model_name: string;
  metrics: Record<string, number>;
  claims_count: number;
  token_stats: Record<string, unknown>;
  latency_ms: number;
  created_at: string;
}

export interface IndiaMlEvaluation {
  available: boolean;
  region?: string;
  weights_digest?: string;
  device?: string;
  disclosure?: string;
  india_all_68_chips?: Record<string, unknown>;
  india_unseen_28_chips?: Record<string, unknown>;
}

export interface IncidentDetail extends Incident {
  media: MediaItem[];
  analyses: CVAnalysis[];
  assessments: AssessmentItem[];
  claims?: ClaimItem[];
  reports: ReportItem[];
  audit_events: Array<{ id: string; action: string; entity_type: string; created_at: string }>;
}

export interface SatelliteScene {
  id: string;
  dataset_id: string;
  provider: string;
  platform: string;
  sensor: string;
  product_type: string;
  acquisition_at: string;
  bbox: number[];
  footprint: Record<string, unknown>;
  crs: string;
  resolution_m: number;
  bands: string[];
  cloud_cover: number | null;
  processing_level: string;
  licence: string;
  checksum: string;
  status: string;
  qc_status: string;
  metadata: Record<string, unknown>;
}

export interface SystemStatus {
  backend: string;
  database: string;
  offline_mode: boolean;
  hardware: {
    platform: string;
    machine: string;
    python: string;
    cpu_count: number;
    mps_available: boolean;
    disk_free_gb: number;
  };
  ollama: {
    reachable: boolean;
    base_url: string;
    configured_chat_model: string;
    configured_embed_model: string;
    installed_models: Array<{ name: string; size: number }>;
  };
  cv_model: {
    name: string;
    version: string;
    weights_loaded: boolean;
    maturity_state: string;
    weights_digest: string;
    checkpoint_path: string;
  };
  counts: Record<string, number>;
}

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const msg = body?.error?.message || body?.detail || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; offline_mode: boolean; model_provider: string }>("/health"),
  systemStatus: () => request<SystemStatus>("/system/status"),
  systemAudit: () => request<{ items: Array<{ id: string; action: string; entity_type: string; entity_id: string; incident_id: string | null; created_at: string }> }>("/system/audit"),
  listIncidents: () => request<{ items: Incident[]; total: number }>("/incidents"),
  getIncident: (id: string) => request<IncidentDetail>(`/incidents/${id}`),
  createIncident: (payload: {
    title: string;
    hazard_type: string;
    description: string;
    location: LocationInfo;
  }) =>
    request<Incident>("/incidents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadMedia: async (incidentId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<MediaItem>(`/incidents/${incidentId}/media`, { method: "POST", body: form });
  },
  runCVAnalysis: (mediaId: string) =>
    request<CVAnalysis>(`/media/${mediaId}/analyses`, { method: "POST" }),
  reviewCVAnalysis: (analysisId: string, review_status: "confirmed" | "incorrect" | "uncertain", notes: string) =>
    request(`/analyses/${analysisId}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ review_status, notes }),
    }),
  startAssessment: (incidentId: string, analysis_ids: string[], arm?: "arm_a_llm" | "arm_b_llm_rag" | "arm_c_multi_agent", scene_ids: string[] = []) =>
    request<AssessmentItem>(`/incidents/${incidentId}/assessments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        analysis_ids,
        scene_ids,
        include_guidance: true,
        include_geospatial: true,
        include_resource_planning: true,
        arm: arm ?? "arm_c_multi_agent",
      }),
    }),
  listIncidentClaims: (incidentId: string) =>
    request<{ items: ClaimItem[]; total: number }>(`/incidents/${encodeURIComponent(incidentId)}/claims`),
  reviewClaim: (claimId: string, decision: "approved" | "edited" | "rejected", notes: string, edited_claim_text?: string) =>
    request<ClaimItem>(`/claims/${encodeURIComponent(claimId)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, notes, edited_claim_text }),
    }),
  reviewAssessment: (assessmentId: string, decision: "approved" | "rejected", notes: string) =>
    request<AssessmentItem>(`/assessments/${assessmentId}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision, notes }),
    }),
  createReport: (incidentId: string, assessment_id: string | null) =>
    request<ReportItem>(`/incidents/${incidentId}/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ assessment_id }),
    }),
  approveReport: (reportId: string, decision: "approved" | "rejected") =>
    request<ReportItem>(`/reports/${reportId}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    }),
  searchGuidance: (q: string) =>
    request<{
      results: Array<{
        source_id: string;
        chunk_id: string;
        title: string;
        publisher: string;
        published_at: string;
        section: string;
        text: string;
        score: number;
      }>;
    }>(`/guidance/search?q=${encodeURIComponent(q)}`),
  askKnowledge: (payload: {
    query: string;
    incident_id?: string | null;
    top_k?: number;
    history?: Array<{ role: string; text: string }>;
  }) =>
    request<{
      query: string;
      answer: string;
      citations: Array<{
        source_id: string;
        title: string;
        publisher: string;
        section: string;
        score: number;
      }>;
      chunks: Array<{
        source_id: string;
        chunk_id: string;
        title: string;
        publisher: string;
        published_at: string;
        section: string;
        text: string;
        score: number;
      }>;
      model_used: string;
      grounded: boolean;
    }>("/knowledge/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  checkLiveFlood: (lat: number, lon: number, label?: string) =>
    request<{
      label: string;
      latitude: number;
      longitude: number;
      live_available: boolean;
      source: string;
      fetched_at: string;
      river_discharge_m3s: number | null;
      river_discharge_mean_m3s: number | null;
      river_discharge_peak_7d_m3s: number | null;
      rain_24h_mm: number | null;
      rain_72h_mm: number | null;
      risk_level: "Normal" | "Elevated" | "High" | "Unknown";
      risk_reason: string;
      cached: boolean;
    }>(`/live/flood-check?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}${label ? `&label=${encodeURIComponent(label)}` : ""}`),
  getLiveIndiaWatch: (limit = 10) =>
    request<{
      items: Array<{
        id: string;
        state: string;
        district: string;
        river: string;
        lat: number;
        lon: number;
        live_available: boolean;
        river_discharge_m3s: number | null;
        rain_24h_mm: number | null;
        rain_72h_mm: number | null;
        risk_level: "Normal" | "Elevated" | "High" | "Unknown";
        risk_reason: string;
      }>;
      total: number;
      live_connected: boolean;
      elevated_count: number;
      fetched_at: string;
    }>(`/live/india-watch?limit=${limit}`),
  listGuidanceSources: () =>
    request<{
      items: Array<{
        id: string;
        title: string;
        publisher: string;
        published_at: string;
        hazard_type: string;
        region: string;
        licence: string;
        is_active: boolean;
      }>;
    }>("/guidance/sources"),
  listDatasets: () =>
    request<{
      items: Array<{
        id: string;
        name: string;
        version: string;
        source_url: string;
        licence: string;
        modality: string;
        classes: string[];
        status: string;
        notes: string;
      }>;
    }>("/datasets"),
  mlOverview: () =>
    request<{
      active_model: { name: string; version: string; weights_loaded: boolean; maturity_state: string; weights_digest: string; device: string };
      models: Array<{ id: string; name: string; version: string; weights_digest: string; maturity_state: string; dataset_version: string; created_at: string }>;
      training_runs: Array<{ id: string; model_name: string; status: string; metrics: Record<string, unknown>; created_at: string }>;
      experiments: Array<{ id: string; title: string; hypothesis: string; status: string; notes: string; created_at: string }>;
    }>("/ml/overview"),
  createExperiment: (payload: { title: string; hypothesis: string; notes: string }) =>
    request("/ml/experiments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listGeospatialLayers: () =>
    request<{
      items: Array<{
        id: string;
        incident_id: string | null;
        name: string;
        layer_type: string;
        crs: string;
        source_name: string;
        bbox: number[];
        metadata: Record<string, unknown>;
        created_at: string;
      }>;
    }>("/geospatial/layers"),
  uploadGeospatialLayer: async (name: string, file: File, incidentId?: string) => {
    const form = new FormData();
    form.append("name", name);
    if (incidentId) form.append("incident_id", incidentId);
    form.append("file", file);
    return request("/geospatial/layers", { method: "POST", body: form });
  },
  listResources: () =>
    request<{
      items: Array<{
        id: string;
        name: string;
        resource_type: string;
        quantity_total: number;
        quantity_available: number;
        location_label: string;
        latitude: number | null;
        longitude: number | null;
        verified_at: string;
        verified_by: string;
        status: string;
      }>;
    }>("/resources"),
  createResource: (payload: {
    name: string;
    resource_type: string;
    quantity_total: number;
    quantity_available: number;
    location_label: string;
    latitude: number | null;
    longitude: number | null;
    status: "verified" | "unverified" | "depleted";
  }) =>
    request("/resources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listSatelliteScenes: (location?: string) =>
    request<{ items: SatelliteScene[]; total: number }>(
      `/satellite/scenes${location ? `?location=${encodeURIComponent(location)}` : ""}`
    ),
  getSatelliteScene: (sceneId: string) =>
    request<
      SatelliteScene & {
        products: Array<{ id: string; product_type: string; preset_name: string; image_url: string; bbox: number[]; crs: string; area_km2: number | null; created_at: string }>;
        jobs: Array<{ id: string; algorithm: string; status: string; started_at: string; qc: Record<string, unknown> }>;
      }
    >(`/satellite/scenes/${encodeURIComponent(sceneId)}`),
  renderSatelliteScene: (sceneId: string, preset: string, contrast = 1.0, brightness = 0.0) =>
    request<{
      product: { id: string; scene_id: string; product_type: string; preset_name: string; image_url: string; bbox: number[]; crs: string; area_km2: number | null };
      job: { id: string; algorithm: string; status: string };
    }>(`/satellite/scenes/${encodeURIComponent(sceneId)}/render?preset=${encodeURIComponent(preset)}&contrast=${contrast}&brightness=${brightness}`, {
      method: "POST",
    }),
  segmentSatelliteScene: (sceneId: string) =>
    request<{
      product_id: string;
      image_url: string;
      geotiff_url?: string;
      bbox: number[];
      crs: string;
      estimated_flood_area_km2: number;
      area_calculation_method?: string;
      pixel_area_m2?: number | null;
      prediction: CVAnalysis["prediction"];
    }>(`/satellite/scenes/${encodeURIComponent(sceneId)}/segment`, {
      method: "POST",
    }),
  listSatelliteProviders: () =>
    request<{
      items: Array<{
        provider_id: string;
        platform: string;
        sensor: string;
        supported_presets: string[];
        licence: string;
        offline_ready: boolean;
        notes: string;
      }>;
    }>("/satellite/providers"),
  compareSatelliteScenes: (pre_scene_id: string, post_scene_id: string, auto_resample = false) =>
    request<{
      pre_scene_id: string;
      pre_acquisition_at: string;
      post_scene_id: string;
      post_acquisition_at: string;
      valid_pixels: number;
      pre_water_km2: number;
      post_water_km2: number;
      delta_km2: number;
      new_water_km2: number;
      receded_water_km2: number;
      resampled?: boolean;
      caveat: string;
    }>("/satellite/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pre_scene_id, post_scene_id, auto_resample }),
    }),
  verifyDataset: (datasetId: string) =>
    request<{ dataset_id: string; stage: string; valid: boolean; total_samples?: number; errors: string[] }>(
      `/datasets/${encodeURIComponent(datasetId)}/verify`
    ),
  verifyCheckpoint: () =>
    request<{
      exists: boolean;
      valid: boolean;
      weights_digest?: string;
      maturity_state: string;
      dataset_provenance?: string;
      test_metrics?: Record<string, unknown>;
    }>("/ml/checkpoint/verify"),
  analyzeExposure: (
    bbox: number[],
    exposure_geojson_path?: string,
    india_layer?: "india_settlements" | "india_districts" | "india_rivers" | "india_osm_critical_infra",
    geometry?: Record<string, unknown>
  ) =>
    request<{
      status: string;
      method?: string;
      dataset_provenance?: string | null;
      reason?: string;
      affected_count: number | null;
      population_field_available?: boolean;
      population_method?: string | null;
      population_estimate: number | null;
      affected_features?: Array<{ name: string; category: string; bbox: number[] }>;
      limitations: string[];
    }>("/exposure/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bbox, exposure_geojson_path, india_layer, geometry }),
    }),
  getSceneComparisonLayers: (sceneId: string) =>
    request<{
      scene_id: string;
      reference_layers: Array<{
        kind: string;
        label: string;
        product_id: string;
        image_url: string;
        bbox: number[];
        area_km2: number;
      }>;
      terrain: {
        available: boolean;
        dataset?: string;
        tile?: string;
        elevation_min_m?: number;
        elevation_mean_m?: number;
        elevation_max_m?: number;
        slope_mean_deg?: number;
        slope_max_deg?: number;
        hillshade_url?: string;
        bbox?: number[];
        reason?: string;
      };
      external_usb_mounted: boolean;
    }>(`/satellite/scenes/${encodeURIComponent(sceneId)}/comparison-layers`),
  getSatelliteMosaics: () =>
    request<{
      mosaics: {
        assam_s1_mosaic?: { image_url: string; bbox: number[]; chip_count: number };
        assam_s2_mosaic?: { image_url: string; bbox: number[]; chip_count: number };
      };
      external_usb_mounted: boolean;
    }>("/satellite/mosaics"),
  exportMapGeoJSON: (payload: Record<string, unknown>) =>
    request<{ id: string; download_url: string }>("/map/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getIndiaStates: () =>
    request<{ items: IndiaStateItem[]; total: number; provenance: Record<string, unknown> }>("/geospatial/india/states"),
  queryIndiaContext: (payload: { latitude?: number; longitude?: number; bbox?: number[]; geometry?: Record<string, unknown>; river_buffer_km?: number; settlement_buffer_km?: number }) =>
    request<IndiaContextResponse>("/geospatial/india/context", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  runInvestigation: (payload: { incident_id: string; arm: "arm_a_llm" | "arm_b_llm_rag" | "arm_c_multi_agent"; analysis_ids?: string[]; scene_ids?: string[]; ablations?: { use_rag: boolean; use_geospatial: boolean; use_verifier: boolean; single_agent_mode: boolean } }) =>
    request<{ assessment_id: string; research_run_id: string; arm: string; status: string; result: AssessmentItem["result"]; events: AgentEventItem[] }>("/investigation/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  compareArms: (payload: { incident_id: string; analysis_ids?: string[]; scene_ids?: string[] }) =>
    request<{ incident_id: string; arms: Array<{ assessment_id: string; research_run_id: string; arm: string; result: AssessmentItem["result"]; events: AgentEventItem[] }> }>("/investigation/compare-arms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listResearchRuns: () => request<{ items: ResearchRunItem[]; total: number }>("/research/runs"),
  getBenchmarkSummary: () =>
    request<{
      available: boolean;
      generated_at_utc?: string;
      experiment_metadata?: Record<string, unknown>;
      retrieval_benchmark?: { query_count: number; recall_at_1: number; recall_at_3: number; recall_at_5: number; mrr: number };
      arm_and_ablation_summary?: Array<{
        config_id: string;
        cases_evaluated: number;
        avg_claims_per_case: number;
        verified_claim_rate: number;
        spatial_consistency_rate: number;
        contradiction_precision: number;
        contradiction_recall: number;
        avg_latency_ms: number;
      }>;
    }>("/research/benchmark-summary"),
  getIndiaMlEvaluation: () => request<IndiaMlEvaluation>("/ml/india-evaluation"),
  evaluateGuidance: (queries: Array<{ query: string; expected_source_ids: string[]; region?: string }>, top_k = 5) =>
    request<{ query_count: number; recall_at_1: number; recall_at_3: number; mrr: number; details: Array<Record<string, unknown>> }>("/guidance/evaluate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ queries, top_k }),
    }),
};
