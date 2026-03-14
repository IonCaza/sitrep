const BASE = "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export const api = {
  listProjects: () => request<any[]>("/projects"),
  createProject: (data: any) =>
    request<any>("/projects", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listSessions: (projectId: string, activeOnly = true) =>
    request<any[]>(
      `/projects/${projectId}/sessions?active_only=${activeOnly}`
    ),
  getSession: (sessionId: string) => request<any>(`/sessions/${sessionId}`),

  listDecisions: (projectId: string) =>
    request<any[]>(`/projects/${projectId}/decisions`),
  getDecision: (decisionId: string) =>
    request<any>(`/decisions/${decisionId}`),
  resolveDecision: (decisionId: string, data: any) =>
    request<any>(`/decisions/${decisionId}/resolve`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listClaims: (projectId: string) =>
    request<any[]>(`/projects/${projectId}/claims`),

  listBranches: (projectId: string) =>
    request<any[]>(`/projects/${projectId}/branches`),

  listEscalations: (projectId: string) =>
    request<any[]>(`/projects/${projectId}/escalations`),
  resolveEscalation: (escalationId: string, data: any) =>
    request<any>(`/escalations/${escalationId}/resolve`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
};
