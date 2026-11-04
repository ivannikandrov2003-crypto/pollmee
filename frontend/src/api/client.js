const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `Ошибка API: ${response.status}`);
  return payload;
}

export const apiClient = {
  listInterviews: () => request("/api/v1/interviews"),
  startInterview: (payload) =>
    request("/api/v1/interviews", { method: "POST", body: JSON.stringify(payload) }),
  getInterview: (id) => request(`/api/v1/interviews/${id}`),
  askQuestion: (id, question) =>
    request(`/api/v1/interviews/${id}/questions`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  getProfileQuality: (id) => request(`/api/v1/interviews/${id}/profile-quality`),
  getAnalytics: (id, questionId, payload) =>
    request(`/api/v1/interviews/${id}/questions/${questionId}/analytics`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  closeInterview: (id) =>
    request(`/api/v1/interviews/${id}/close`, { method: "POST" }),
  deleteInterview: (id) =>
    request(`/api/v1/interviews/${id}`, { method: "DELETE" }),
};
