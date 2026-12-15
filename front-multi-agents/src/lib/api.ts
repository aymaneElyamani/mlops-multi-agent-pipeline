import type {
  ApprovalRequestPayload,
  AuthTokenResponse,
  Dataset,
  PipelineRunResponse,
  PipelineRunSummary,
  PredictionResponse,
  ServedModelInfo,
  User,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_URL || "/api").replace(/\/+$/, "");
const TOKEN_STORAGE_KEY = "mlops_access_token";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage failures in restricted browser modes.
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((item: { msg?: string; loc?: string[] }) =>
          item.msg ? `${item.loc?.slice(-1)[0] ?? "field"}: ${item.msg}` : JSON.stringify(item)
        )
        .join("; ");
    }
  } catch {
    // Fall back to HTTP status text when body is not JSON.
  }
  return `Request failed (${response.status} ${response.statusText})`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  // Auth endpoints
  register(username: string, password: string): Promise<AuthTokenResponse> {
    return request<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  },

  login(username: string, password: string): Promise<AuthTokenResponse> {
    return request<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  },

  me(): Promise<User> {
    return request<User>("/auth/me");
  },

  // Dataset endpoints
  listDatasets(): Promise<Dataset[]> {
    return request<Dataset[]>("/datasets");
  },

  uploadDataset(file: File): Promise<Dataset> {
    const form = new FormData();
    form.append("file", file);
    return request<Dataset>("/datasets/upload", {
      method: "POST",
      body: form,
    });
  },

  deleteDataset(datasetId: string): Promise<void> {
    return request<void>(`/datasets/${encodeURIComponent(datasetId)}`, {
      method: "DELETE",
    });
  },

  // Pipeline conversation endpoints
  listRuns(): Promise<PipelineRunSummary[]> {
    return request<PipelineRunSummary[]>("/pipeline/runs");
  },

  createRun(payload: {
    dataset_id?: string;
    dataset_ref?: string;
    objective: string;
    title?: string;
  }): Promise<PipelineRunResponse> {
    return request<PipelineRunResponse>("/pipeline/runs", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getRun(runId: string): Promise<PipelineRunResponse> {
    return request<PipelineRunResponse>(`/pipeline/runs/${encodeURIComponent(runId)}`);
  },

  resumeRun(runId: string, payload: ApprovalRequestPayload): Promise<PipelineRunResponse> {
    return request<PipelineRunResponse>(`/pipeline/runs/${encodeURIComponent(runId)}/resume`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  sendMessage(
    runId: string,
    payload: { message: string; dataset_id?: string }
  ): Promise<PipelineRunResponse> {
    return request<PipelineRunResponse>(`/pipeline/runs/${encodeURIComponent(runId)}/messages`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  deleteRun(runId: string): Promise<void> {
    return request<void>(`/pipeline/runs/${encodeURIComponent(runId)}`, {
      method: "DELETE",
    });
  },

  // Public model serving endpoints (no login required)
  getServedModel(runId: string): Promise<ServedModelInfo> {
    return request<ServedModelInfo>(`/serve/${encodeURIComponent(runId)}`);
  },

  predictServedModel(
    runId: string,
    inputs: Record<string, unknown>
  ): Promise<PredictionResponse> {
    return request<PredictionResponse>(`/serve/${encodeURIComponent(runId)}/predict`, {
      method: "POST",
      body: JSON.stringify({ inputs }),
    });
  },

  async downloadArtifact(downloadUrl: string, filename: string): Promise<void> {
    const token = getStoredToken();
    const url = downloadUrl.startsWith("http") ? downloadUrl : `${API_BASE}${downloadUrl}`;
    const response = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!response.ok) {
      throw new ApiError(await parseErrorMessage(response), response.status);
    }
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(objectUrl);
  },
};
