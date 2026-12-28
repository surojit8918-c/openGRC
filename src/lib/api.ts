export class ApiError extends Error {
  constructor(
    public status: number,
    public errors: Record<string, string[]> | null,
    message: string,
  ) {
    super(message);
  }
}

function csrfToken(): string {
  const m = document.cookie.match(/(?:^|; )csrftoken=([^;]*)/);
  return m ? decodeURIComponent(m[1]) : "";
}

// Ask Django to set the csrftoken cookie (call once before the first POST, e.g. on the login page).
export async function ensureCsrf(): Promise<void> {
  await fetch("/api/auth/csrf/", { credentials: "include" });
}

interface Options {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  formData?: FormData;
}

// All paths are relative to /api, e.g. api("/projects/")
export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const method = opts.method ?? (opts.body !== undefined || opts.formData ? "POST" : "GET");
  const headers: Record<string, string> = { Accept: "application/json" };
  if (method !== "GET") headers["X-CSRFToken"] = csrfToken();

  let body: BodyInit | undefined;
  if (opts.formData) {
    body = opts.formData;
  } else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }

  const res = await fetch(`/api${path}`, { method, headers, body, credentials: "include" });
  if (res.status === 204) return undefined as T;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(res.status, data?.errors ?? null, data?.detail ?? res.statusText);
  }
  return data as T;
}
