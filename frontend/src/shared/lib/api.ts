import { useAuthStore } from "@/shared/stores/authStore";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(message: string, status: number, code = "api_error", details: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken, setTokens, clearSession } = useAuthStore.getState();
  if (!refreshToken) {
    clearSession();
    return null;
  }

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/auth/refresh/`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh: refreshToken }),
        });
        if (!res.ok) {
          clearSession();
          return null;
        }
        const data = await res.json();
        const nextRefresh = data.refresh ?? refreshToken;
        setTokens(data.access, nextRefresh);
        return data.access as string;
      } catch {
        clearSession();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }

  return refreshPromise;
}

interface RequestOptions extends RequestInit {
  skipAuth?: boolean;
  skipOrgHeader?: boolean;
}

export async function apiRequest<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { skipAuth = false, skipOrgHeader = false, headers: customHeaders, ...rest } = options;
  const state = useAuthStore.getState();

  const buildHeaders = (token: string | null): Record<string, string> => {
    const h: Record<string, string> = {
      ...(customHeaders as Record<string, string>),
    };
    if (!(rest.body instanceof FormData) && !h["Content-Type"]) {
      h["Content-Type"] = "application/json";
    }
    if (!skipAuth && token) {
      h["Authorization"] = `Bearer ${token}`;
    }
    if (!skipOrgHeader && state.activeOrgId) {
      h["X-Organization-ID"] = state.activeOrgId;
    }
    return h;
  };

  const url = endpoint.startsWith("http") ? endpoint : `${API_BASE_URL}${endpoint}`;
  let response = await fetch(url, {
    ...rest,
    headers: buildHeaders(state.accessToken),
  });

  if (response.status === 401 && !skipAuth && state.refreshToken) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      response = await fetch(url, {
        ...rest,
        headers: buildHeaders(newAccess),
      });
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const payload = await response.json().catch(() => null);

  if (!response.ok) {
    const errObj = payload?.error;
    const message =
      errObj?.message ||
      payload?.detail ||
      "Falha na comunicação com o servidor NEXUS.";
    throw new ApiError(
      message,
      response.status,
      errObj?.code || "http_error",
      errObj?.details || payload
    );
  }

  return payload as T;
}
