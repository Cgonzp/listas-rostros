const apiUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Health = { status: "ok"; database: "ok" };
export type UserProfile = {
  id: string;
  email: string;
  role: "estudiante" | "profesor" | "administrador";
  display_name: string;
};
export type Course = {
  id: string;
  code: string;
  name: string;
  professor_id: string;
  created_at: string;
};

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(`${apiUrl}${path}`, {
    ...options,
    credentials: "include",
    headers,
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new Error(body.detail ?? `API respondió ${response.status}`);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export async function getHealth(): Promise<Health> {
  const response = await fetch(`${apiUrl}/health`);
  if (!response.ok) throw new Error(`API respondió ${response.status}`);
  return (await response.json()) as Health;
}

export async function loginUser(email: string, password: string): Promise<string> {
  const result = await request<{ csrf_token: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  return result.csrf_token;
}

export function getMe(): Promise<UserProfile> {
  return request<UserProfile>("/auth/me");
}

export function getCourses(): Promise<Course[]> {
  return request<Course[]>("/courses");
}

export function logoutUser(csrfToken: string): Promise<void> {
  return request<void>("/auth/logout", {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken },
  });
}
