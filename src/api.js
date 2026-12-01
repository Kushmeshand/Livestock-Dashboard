export const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const WS_URL = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws/live";

async function fetchJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${path}`);
  return res.json();
}

export const LivestockAPI = {
  getHealth: () => fetchJson("/api/health"),
  getAnimals: () => fetchJson("/api/animals"),
  getAnimal: (id) => fetchJson(`/api/animals/${id}`),
  getLatestTelemetry: (id, src) => fetchJson(`/api/animals/${id}/telemetry/latest?source_type=${src}`),
  getHistory: (id, src, limit = 60) => fetchJson(`/api/animals/${id}/telemetry/history?source_type=${src}&limit=${limit}`),
  getDevices: (id) => fetchJson(`/api/animals/${id}/devices`),
  getRisks: (id, src) => fetchJson(`/api/animals/${id}/risks?source_type=${src}`),
  getAlerts: (id, src, includeResolved = false) =>
    fetchJson(`/api/animals/${id}/alerts?source_type=${src}&include_resolved=${includeResolved}`),
  acknowledgeAlert: (alertId) => fetchJson(`/api/alerts/${alertId}/acknowledge`, { method: "POST" }),
  resolveAlert: (alertId) => fetchJson(`/api/alerts/${alertId}/resolve`, { method: "POST" }),
  getBaseline: (id, src) => fetchJson(`/api/animals/${id}/baseline?source_type=${src}`),
  getBehaviourEvents: (id, src) => fetchJson(`/api/animals/${id}/behaviour-events?source_type=${src}`),
  getLocation: (id, src) => fetchJson(`/api/animals/${id}/location?source_type=${src}`),
  getFeeding: (id, src) => fetchJson(`/api/animals/${id}/feeding?source_type=${src}`),
  getDrinking: (id, src) => fetchJson(`/api/animals/${id}/drinking?source_type=${src}`),
  getModelPerformance: () => fetchJson("/api/analytics/model-performance"),
  getDatasetSummary: () => fetchJson("/api/analytics/dataset-summary"),
};