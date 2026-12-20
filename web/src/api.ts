import type { Analysis, QueueDeal, ScenarioState, Provider, LiveApproval } from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch("/api" + path, init);
  if (!r.ok) {
    const error = await r.json().catch(() => null);
    throw new Error(
      typeof error?.detail === "string"
        ? error.detail
        : "Could not load this scenario. Check the API and inputs.",
    );
  }
  return r.json();
}

export async function fetchQueue(): Promise<QueueDeal[]> {
  return (await request<{ deals: QueueDeal[] }>("/queue?portfolio=true")).deals;
}

export function solveDeal(
  id: string,
  state: ScenarioState,
  signal: AbortSignal,
  consent?: LiveApproval,
) {
  return request<Analysis>(`/deal/${encodeURIComponent(id)}/${consent ? "live" : "solve"}`, {
    signal,
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...state, ...consent }),
  });
}

export const fetchHealth = () => request<{ provider: Provider | null }>("/health");

export function analyzeCustom(
  input: import("./types").CustomThread,
  provider: Provider | null,
  signal: AbortSignal,
) {
  return request<Analysis>("/analyze", {
    signal,
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...input, consent: provider ? { approved: true, provider } : null }),
  });
}

export function fetchSaved(id: string, step: number, signal: AbortSignal) {
  return request<Analysis>(`/deal/${encodeURIComponent(id)}/saved?step=${step}`, { signal });
}

export function fetchRecording(signal: AbortSignal) {
  return request<Analysis>("/demo/groq", { signal });
}

export function simulate(input: import("./types").Experiment, signal: AbortSignal) {
  return request<import("./types").Simulation>("/simulate", {
    signal,
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(input),
  });
}
