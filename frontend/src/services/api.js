const RAW_ROOT = (import.meta.env.VITE_API_BASE_URL || "")
  .trim()
  .replace(/\/+$/, "")
  .replace(/\/api$/i, "");
const API_ROOT = RAW_ROOT
  ? /^https?:\/\//i.test(RAW_ROOT)
    ? RAW_ROOT
    : `https://${RAW_ROOT}`
  : "";
const API_BASE = API_ROOT ? `${API_ROOT}/api` : "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(
      `Backend API unreachable or returned non-JSON (${res.status}). Set VITE_API_BASE_URL to your Render backend URL.`
    );
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Request failed. Please try again.");
  }
  return data;
}

export const api = {
  getChapters: () => request("/chapters"),
  runIngestion: (force = false) =>
    request("/ingestion/run", { method: "POST", body: JSON.stringify({ force }) }),
  getTemplates: () => request("/templates"),
  createTemplate: (payload) =>
    request("/templates", { method: "POST", body: JSON.stringify(payload) }),
  listPapers: () => request("/papers"),
  createPaper: (payload) =>
    request("/papers", { method: "POST", body: JSON.stringify(payload) }),
  generatePaper: (paperId) =>
    request(`/papers/${paperId}/generate`, { method: "POST" }),
  getPaper: (paperId) => request(`/papers/${paperId}`),
  regenerateUnlocked: (paperId) =>
    request(`/papers/${paperId}/regenerate-unlocked`, { method: "POST" }),
  lockQuestion: (questionId, isLocked) =>
    request(`/questions/${questionId}/lock`, {
      method: "POST",
      body: JSON.stringify({ is_locked: isLocked }),
    }),
  regenerateQuestion: (questionId) =>
    request(`/questions/${questionId}/regenerate`, { method: "POST" }),
  refineQuestion: (questionId, instruction) =>
    request(`/questions/${questionId}/refine`, {
      method: "POST",
      body: JSON.stringify({ instruction }),
    }),
  editQuestion: (questionId, payload) =>
    request(`/questions/${questionId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteQuestion: (questionId) =>
    request(`/questions/${questionId}`, { method: "DELETE" }),
  exportUrl: (paperId, docType) =>
    `${API_BASE}/papers/${paperId}/export?doc=${docType}`,

  // Admin AI & RAG Monitoring endpoints
  adminOverview: () => request("/admin/overview"),
  adminNcertSources: () => request("/admin/ncert-sources"),
  adminNcertFetch: (force = false) =>
    request(`/admin/ncert/fetch?force=${force}`, { method: "POST" }),
  adminRebuildChapter: (code) =>
    request(`/admin/ncert/rebuild/${code}`, { method: "POST" }),
  adminIngestionHistory: () => request("/admin/ingestion-history"),
  adminVectorDb: () => request("/admin/vector-db"),
  adminAiHealth: () => request("/admin/ai-health"),
  adminAiHealthCheck: () => request("/admin/ai-health/check", { method: "POST" }),
  adminTraces: (limit = 100) => request(`/admin/traces?limit=${limit}`),
  adminEvalRetrieval: () => request("/admin/eval/retrieval", { method: "POST" }),
  adminEvalScenarios: () => request("/admin/eval/scenarios", { method: "POST" }),
  adminEvalValidation: () => request("/admin/eval/validation", { method: "POST" }),
  adminEvalSecurity: () => request("/admin/eval/security", { method: "POST" }),
  adminRunTests: () => request("/admin/tests/run", { method: "POST" }),
  adminTestReports: () => request("/admin/tests/reports"),
};
