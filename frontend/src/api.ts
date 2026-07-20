import type {
  AddLinePayload,
  CountDetailResponse,
  CountLine,
  CountSession,
  CountSummary,
  InventoryItem,
  LineCorrectionPayload,
  TokenResponse,
  VoiceTranscriptionResponse,
} from "./types";

export const TOKEN_STORAGE_KEY = "barometers_token";
export const COUNT_STORAGE_KEY = "barometers_count_id";

function mimeTypeToExtension(mimeType: string): "webm" | "ogg" | "mp4" | "wav" {
  const normalized = mimeType.toLowerCase();
  if (normalized.includes("ogg")) {
    return "ogg";
  }
  if (normalized.includes("mp4") || normalized.includes("m4a")) {
    return "mp4";
  }
  if (normalized.includes("wav")) {
    return "wav";
  }
  return "webm";
}

function getToken(): string | null {
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers ?? {});
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`/api${path}`, {
    ...init,
    headers,
  });

  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new Error(data?.detail || `Request failed (${response.status})`);
  }

  return data as T;
}

export function hasToken(): boolean {
  return Boolean(getToken());
}

export function clearSession(): void {
  window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  window.sessionStorage.removeItem(COUNT_STORAGE_KEY);
}

export async function login(email: string, password: string): Promise<TokenResponse> {
  return requestJson<TokenResponse>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export async function signup(email: string, password: string, role: string, outlet_id: string): Promise<TokenResponse> {
  return requestJson<TokenResponse>("/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, role, outlet_id }),
  });
}

export async function loadInventoryItems(): Promise<InventoryItem[]> {
  return requestJson<InventoryItem[]>("/inventory/");
}

export async function createCountSession(): Promise<CountSession> {
  return requestJson<CountSession>("/counts/", { method: "POST" });
}

export async function listCountHistory(limit = 20, before?: string): Promise<CountSummary[]> {
  const query = new URLSearchParams({ limit: String(limit) });
  if (before) {
    query.set("before", before);
  }
  return requestJson<CountSummary[]>(`/counts/?${query.toString()}`);
}

export async function loadCountDetail(countId: string): Promise<CountDetailResponse> {
  return requestJson<CountDetailResponse>(`/counts/${countId}`);
}

export async function createCountLine(countId: string, payload: AddLinePayload): Promise<CountLine> {
  return requestJson<CountLine>(`/counts/${countId}/lines`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function updateCountLine(countId: string, lineId: string, payload: LineCorrectionPayload): Promise<CountLine> {
  return requestJson<CountLine>(`/counts/${countId}/lines/${lineId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function finalizeCountSession(countId: string): Promise<CountSession> {
  return requestJson<CountSession>(`/counts/${countId}/finalize`, { method: "POST" });
}

export async function transcribeAudio(blob: Blob, language: "en" | "hi"): Promise<VoiceTranscriptionResponse> {
  const formData = new FormData();
  const fallbackMimeType = "audio/webm;codecs=opus";
  const mimeType = blob.type || fallbackMimeType;
  const extension = mimeTypeToExtension(mimeType);
  const normalizedBlob = new Blob([blob], { type: mimeType });
  formData.append("file", normalizedBlob, `count-${Date.now()}.${extension}`);
  formData.append("language", language);

  const headers = new Headers();
  const token = getToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch("/api/voice/transcribe", {
    method: "POST",
    headers,
    body: formData,
  });
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    throw new Error(data?.detail || `Request failed (${response.status})`);
  }
  return data as VoiceTranscriptionResponse;
}