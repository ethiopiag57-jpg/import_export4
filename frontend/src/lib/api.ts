export interface ApiError {
  code: string;
  message: string;
  fields?: Record<string, string[]>;
  status?: number;
}

export interface PagedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

function getCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
  return match ? decodeURIComponent(match[2]) : "";
}

let cachedCsrf = "";

export function setCsrfToken(token: string) {
  cachedCsrf = token;
}

export async function ensureCsrf(): Promise<string> {
  const fromCookie = getCookie("csrftoken");
  if (fromCookie) {
    cachedCsrf = fromCookie;
    return fromCookie;
  }
  if (cachedCsrf) return cachedCsrf;
  const res = await fetch("/api/v1/auth/csrf", { credentials: "same-origin" });
  if (res.ok) {
    const data = await res.json();
    cachedCsrf = data.csrfToken || getCookie("csrftoken");
  }
  return cachedCsrf;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string>),
  };

  if (!(options.body instanceof FormData) && !headers["Content-Type"] && options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const csrf = await ensureCsrf();
    if (csrf) headers["X-CSRFToken"] = csrf;
  }

  const res = await fetch(`/api/v1/${path.replace(/^\//, "")}`, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
  });

  if (res.status === 204) return undefined as T;

  const contentType = res.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await res.json() : await res.text();

  if (!res.ok) {
    const err: ApiError =
      typeof payload === "object" && payload !== null
        ? { code: payload.code || "error", message: payload.message || payload.detail || "Request failed", fields: payload.fields, status: res.status }
        : { code: "error", message: String(payload || "Request failed"), status: res.status };
    throw err;
  }
  return payload as T;
}

const getCache = new Map<string, { expires: number; data: unknown }>();
const inflightGets = new Map<string, Promise<unknown>>();

export function clearApiCache() {
  getCache.clear();
}

function getCachedOrFetch<T>(path: string, ttlMs = 15000): Promise<T> {
  const key = path.replace(/^\//, "");
  const now = Date.now();
  const hit = getCache.get(key);
  if (hit && hit.expires > now) {
    return Promise.resolve(hit.data as T);
  }
  const existing = inflightGets.get(key);
  if (existing) {
    return existing as Promise<T>;
  }
  const p = request<T>(key)
    .then((data) => {
      getCache.set(key, { expires: Date.now() + ttlMs, data });
      return data;
    })
    .finally(() => {
      inflightGets.delete(key);
    });
  inflightGets.set(key, p);
  return p;
}

export const api = {
  get: <T>(path: string) => {
    const key = path.replace(/^\//, "");
    const existing = inflightGets.get(key);
    if (existing) return existing as Promise<T>;
    const p = request<T>(key).finally(() => inflightGets.delete(key));
    inflightGets.set(key, p);
    return p;
  },
  getCached: <T>(path: string, ttlMs = 15000) => getCachedOrFetch<T>(path, ttlMs),
  post: <T>(path: string, body?: unknown) => {
    clearApiCache();
    return request<T>(path, { method: "POST", body: body instanceof FormData ? body : JSON.stringify(body ?? {}) });
  },
  patch: <T>(path: string, body: unknown) => {
    clearApiCache();
    return request<T>(path, { method: "PATCH", body: body instanceof FormData ? body : JSON.stringify(body) });
  },
  del: <T>(path: string) => {
    clearApiCache();
    return request<T>(path, { method: "DELETE" });
  },
};

export function unwrapList<T>(data: PagedResponse<T> | T[]): T[] {
  return Array.isArray(data) ? data : data?.results || [];
}

export function fmtMoney(val: string | number | null | undefined, currency = ""): string {
  const num = Number(val ?? 0);
  const formatted = isNaN(num) ? "0.00" : num.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return currency ? `${currency} ${formatted}` : formatted;
}
