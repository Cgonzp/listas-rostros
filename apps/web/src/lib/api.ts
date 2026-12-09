const apiUrl = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export type Health = { status: "ok"; database: "ok" };

export async function getHealth(): Promise<Health> {
  const response = await fetch(`${apiUrl}/health`);
  if (!response.ok) throw new Error(`API respondió ${response.status}`);
  return (await response.json()) as Health;
}
