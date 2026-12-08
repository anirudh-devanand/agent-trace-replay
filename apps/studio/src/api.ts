export type TraceListItem = {
  trace_id: string;
  agent_run_id: string | null;
  source: string;
  status: string;
  created_at: string;
};

export type TraceEvent = {
  sequence: number;
  event_type: string;
  tool_name: string | null;
  service_name: string | null;
  status_code: number | null;
  latency_ms: number | null;
  error_type: string | null;
};

export type TraceDetail = {
  trace_id: string;
  source: string;
  status: string;
  events: TraceEvent[];
};

export type ReplayListItem = {
  replay_id: string;
  trace_id: string;
  status: string;
  failure_injection: boolean;
  passed: number | null;
  failed: number | null;
  duration_ms: number | null;
};

export type ReplayStep = {
  step_id: string;
  step_order: number;
  status: string;
  latency_ms: number | null;
  error_message: string | null;
  expected_result: { injection?: { kind?: string } } | null;
};

export type ReplayDetail = {
  replay_id: string;
  trace_id: string;
  status: string;
  failure_injection: boolean;
  first_failed_step_id: string | null;
  steps: ReplayStep[];
};

export type EvalReport = {
  replay_id: string | null;
  variant: string;
  step_count: number;
  passed: number;
  failed: number;
  score: number;
  first_failed_step_id: string | null;
};

export type EvalCompare = {
  control: EvalReport;
  treatment: EvalReport;
  delta_failed: number;
  treatment_only_failures: string[];
};

const API = "";

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`);
  if (!res.ok) {
    throw new Error(`${path} failed: ${res.status}`);
  }
  return (await res.json()) as T;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    throw new Error(`${path} failed: ${res.status}`);
  }
  return (await res.json()) as T;
}

export const api = {
  traces: () => getJson<{ items: TraceListItem[] }>("/v1/traces"),
  trace: (id: string) => getJson<TraceDetail>(`/v1/traces/${id}`),
  replays: (traceId: string) =>
    getJson<{ items: ReplayListItem[] }>(`/v1/traces/${traceId}/replays`),
  replay: (id: string) => getJson<ReplayDetail>(`/v1/replays/${id}`),
  evalReplay: (id: string, variant: string) =>
    getJson<EvalReport>(`/v1/evals/replays/${id}?variant=${variant}`),
  compare: (control: string, treatment: string) =>
    postJson<EvalCompare>("/v1/evals/compare", {
      control_replay_id: control,
      treatment_replay_id: treatment,
    }),
};
