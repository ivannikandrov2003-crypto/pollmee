// Browser requests stay on the same origin. Vite/reverse proxy forwards /api.
let csrfToken = "";
export const setCsrfToken = (token) => { csrfToken = token || ""; };

export async function request(path, options = {}) {
  const response = await fetch(`/api/v1${path}`, {
    ...options,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}), ...options.headers },
  });
  if (response.status === 204) return null;
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(payload.detail) ? payload.detail.map((item) => item.msg).join("; ") : payload.detail;
    const error = new Error(typeof detail === "string" ? detail : `Ошибка API: ${response.status}`);
    error.status = response.status;
    if (response.status === 401) window.dispatchEvent(new Event("pollmee:unauthorized"));
    throw error;
  }
  return payload;
}
export const send = (path, method, body) => request(path, { method, ...(body === undefined ? {} : { body: JSON.stringify(body) }) });

export const apiClient = {
  listInterviews: () => request("/interviews"),
  startInterview: (payload) => send('/interviews', 'POST', payload),
  getInterview: (id) => request(`/interviews/${id}`),
  askQuestion: (id, question) => send(`/interviews/${id}/questions`, 'POST', { question }),
  getProfileQuality: (id) => request(`/interviews/${id}/profile-quality`),
  getAnalytics: (id, questionId, payload) => send(`/interviews/${id}/questions/${questionId}/analytics`, 'POST', payload),
  closeInterview: (id) => send(`/interviews/${id}/close`, 'POST'),
  deleteInterview: (id) => send(`/interviews/${id}`, 'DELETE'),
};
