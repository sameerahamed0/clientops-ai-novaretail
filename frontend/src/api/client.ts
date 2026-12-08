const API_BASE =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";

const ACCESS_KEY = "clientops_access_token";
const REFRESH_KEY = "clientops_refresh_token";

export function getStoredTokens() {
  return {
    accessToken: localStorage.getItem(ACCESS_KEY),
    refreshToken: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(accessToken: string, refreshToken: string) {
  localStorage.setItem(ACCESS_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
}

export function clearStoredTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function tryRefreshToken(): Promise<string | null> {
  const { refreshToken } = getStoredTokens();
  if (!refreshToken) return null;
  const resp = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });
  if (!resp.ok) {
    clearStoredTokens();
    return null;
  }
  const data = await resp.json();
  setStoredTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOn401 = true
): Promise<T> {
  const { accessToken } = getStoredTokens();
  const headers = new Headers(options.headers || {});
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (resp.status === 401 && retryOn401) {
    const renewed = await tryRefreshToken();
    if (renewed) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!resp.ok) {
    const errPayload = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(errPayload.detail || `Request failed (${resp.status})`);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export async function streamRagQuery(
  body: { question: string; conversation_id?: string | null; top_k?: number },
  onToken: (chunk: string) => void,
  onDone: (payload: { conversation_id: string; message: unknown; retrieved_chunks: unknown[] }) => void
): Promise<void> {
  const { accessToken } = getStoredTokens();
  const resp = await fetch(`${API_BASE}/rag/query/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    },
    body: JSON.stringify(body),
  });
  if (!resp.ok || !resp.body) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || "Streaming query failed");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop() || "";
    for (const evt of events) {
      const line = evt.trim();
      if (!line.startsWith("data:")) continue;
      const parsed = JSON.parse(line.slice(5).trim());
      if (parsed.type === "token") {
        onToken(parsed.content);
      } else if (parsed.type === "done") {
        onDone(parsed.payload);
      }
    }
  }
}

export async function downloadCsvReport(category?: string): Promise<void> {
  const { accessToken } = getStoredTokens();
  const qs = category ? `?category=${encodeURIComponent(category)}` : "";
  const resp = await fetch(`${API_BASE}/analytics/export/csv${qs}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  if (!resp.ok) throw new Error("Failed to export CSV report");
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "clientops_tickets_report.csv";
  a.click();
  URL.revokeObjectURL(url);
}
