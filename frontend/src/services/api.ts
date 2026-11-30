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
  preview_url: string;
  created_at: string;
}

export interface CVAnalysis {
  id: string;
  incident_id: string;
  media_id: string;
  status: string;
  prediction: {
    model?: { name: string; version: string; weights_digest: string; weights_loaded: boolean };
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
    retrieved_guidance?: Array<{
      source_id: string;
      chunk_id: string;
      title: string;
      publisher: string;
      published_at: string;
      section: string;
      text: string;
      score: number;
    }>;
    geospatial_summary?: {
      status: string;
      reason?: string;
      crs?: string;
      distances_km?: Array<{ resource_name: string; straight_line_km: number; note: string }>;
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

export interface IncidentDetail extends Incident {
  media: MediaItem[];
  analyses: CVAnalysis[];
  assessments: AssessmentItem[];
  reports: ReportItem[];
  audit_events: Array<{ id: string; action: string; entity_type: string; created_at: string }>;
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
  startAssessment: (incidentId: string, analysis_ids: string[]) =>
    request<AssessmentItem>(`/incidents/${incidentId}/assessments`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        analysis_ids,
        include_guidance: true,
        include_geospatial: true,
        include_resource_planning: true,
      }),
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
};

