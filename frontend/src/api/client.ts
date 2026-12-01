import type {
  AuditLog,
  DepartmentInfo,
  Department,
  EmployeeCreate,
  EmployeeDetail,
  Employee,
  EmployeeStatus,
  LifecycleResult,
  Me,
  Outcome,
  Page,
  Stats,
  TokenResponse,
} from "../types/api";

/**
 * The access token lives only in this module-level variable (memory). It is never written to
 * localStorage/sessionStorage/cookies, so it cannot be read back by other scripts or survive
 * a tab close. Trade-off: a page reload requires logging in again.
 */
let accessToken: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

export class ApiError extends Error {
  status: number;
  /** Per-field messages when the backend answered 422 (keyed by the last path element). */
  fieldErrors: Record<string, string>;

  constructor(status: number, message: string, fieldErrors: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

interface FastApiValidationItem {
  loc?: (string | number)[];
  msg?: string;
}

function parseError(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return new ApiError(status, detail);
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    for (const raw of detail as FastApiValidationItem[]) {
      const key = String(raw.loc?.[raw.loc.length - 1] ?? "request");
      // Pydantic prefixes custom validator messages with "Value error, "
      fields[key] ??= (raw.msg ?? "Invalid value").replace(/^Value error,\s*/, "");
    }
    return new ApiError(status, "Please correct the highlighted fields.", fields);
  }
  const fallback: Record<number, string> = {
    401: "Your session is no longer valid. Please sign in again.",
    403: "You do not have permission to do that.",
    404: "Not found.",
    409: "This action conflicts with the current state.",
  };
  return new ApiError(status, fallback[status] ?? `Request failed (${status}).`);
}

async function request<T>(
  method: "GET" | "POST",
  path: string,
  options: { body?: unknown; query?: Record<string, string | number | undefined | null>; auth?: boolean } = {},
): Promise<T> {
  const url = new URL(path, window.location.origin);
  for (const [k, v] of Object.entries(options.query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.auth !== false && accessToken) headers.Authorization = `Bearer ${accessToken}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
      credentials: "omit",
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }

  let data: unknown = null;
  if (response.status !== 204) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    // Expired/invalid token on an authenticated call -> end the session. (A failed login is
    // also a 401, but it is made with auth:false and must show its own message instead.)
    if (response.status === 401 && options.auth !== false) onUnauthorized?.();
    throw parseError(response.status, data);
  }
  return data as T;
}

// --- Endpoints (paths and parameters taken from backend/app/api/routes/*) -------------

export const api = {
  login: (username: string, password: string) =>
    request<TokenResponse>("POST", "/api/auth/dev-login", {
      body: { username, password },
      auth: false,
    }),
  me: () => request<Me>("GET", "/api/auth/me"),
  stats: () => request<Stats>("GET", "/api/stats"),
  departments: () => request<DepartmentInfo[]>("GET", "/api/departments"),

  employees: (params: {
    q?: string;
    department?: Department | "";
    status?: EmployeeStatus | "";
    page: number;
    page_size: number;
  }) => request<Page<Employee>>("GET", "/api/employees", { query: params }),
  employee: (id: string) => request<EmployeeDetail>("GET", `/api/employees/${encodeURIComponent(id)}`),
  createEmployee: (body: EmployeeCreate) =>
    request<LifecycleResult>("POST", "/api/employees", { body }),
  offboard: (id: string) =>
    request<LifecycleResult>("POST", `/api/employees/${encodeURIComponent(id)}/offboard`),

  auditLogs: (params: {
    actor?: string;
    action?: string;
    outcome?: Outcome | "";
    page: number;
    page_size: number;
  }) => request<Page<AuditLog>>("GET", "/api/audit-logs", { query: params }),
};
