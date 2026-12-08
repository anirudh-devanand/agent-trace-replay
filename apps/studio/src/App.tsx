import { useEffect, useMemo, useState } from "react";
import {
  api,
  type EvalCompare,
  type EvalReport,
  type ReplayDetail,
  type ReplayListItem,
  type TraceDetail,
  type TraceListItem,
} from "./api";

export default function App() {
  const [traces, setTraces] = useState<TraceListItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const [trace, setTrace] = useState<TraceDetail | null>(null);
  const [replays, setReplays] = useState<ReplayListItem[]>([]);
  const [replay, setReplay] = useState<ReplayDetail | null>(null);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);
  const [compare, setCompare] = useState<EvalCompare | null>(null);
  const [compareOn, setCompareOn] = useState(true);

  useEffect(() => {
    api
      .traces()
      .then((res) => {
        setTraces(res.items);
        if (res.items[0]) setSelectedTraceId(res.items[0].trace_id);
      })
      .catch((err: Error) => setError(err.message + ". Start the API on :8000 or run docker compose."));
  }, []);

  useEffect(() => {
    if (!selectedTraceId) return;
    setReplay(null);
    setEvalReport(null);
    setCompare(null);
    Promise.all([api.trace(selectedTraceId), api.replays(selectedTraceId)])
      .then(([detail, replayList]) => {
        setTrace(detail);
        setReplays(replayList.items);
        if (replayList.items[0]) void loadReplay(replayList.items[0].replay_id);
      })
      .catch((err: Error) => setError(err.message));
  }, [selectedTraceId]);

  async function loadReplay(replayId: string) {
    const detail = await api.replay(replayId);
    const variant = detail.failure_injection ? "inject" : "control";
    const scored = await api.evalReplay(replayId, variant);
    setReplay(detail);
    setEvalReport(scored);
  }

  async function runCompare() {
    const control = replays.find((r) => !r.failure_injection);
    const treatment = replays.find((r) => r.failure_injection);
    if (!control || !treatment) {
      setError("Need one clean replay and one injected replay to compare variants.");
      return;
    }
    const result = await api.compare(control.replay_id, treatment.replay_id);
    setCompare(result);
  }

  const steps = useMemo(() => replay?.steps ?? [], [replay]);

  return (
    <div className="shell">
      <header>
        <div>
          <p className="eyebrow">Agent Trace Studio</p>
          <h1>Inspect traces, replay failures, score variants</h1>
        </div>
        <label className="flag">
          <input
            type="checkbox"
            checked={compareOn}
            onChange={(e) => setCompareOn(e.target.checked)}
          />
          Feature flag: variant compare
        </label>
      </header>

      {error ? <p className="error">{error}</p> : null}

      <main>
        <section>
          <h2>Traces</h2>
          <ul>
            {traces.map((item) => (
              <li key={item.trace_id}>
                <button
                  className={item.trace_id === selectedTraceId ? "active" : ""}
                  onClick={() => setSelectedTraceId(item.trace_id)}
                >
                  <strong>{item.trace_id}</strong>
                  <span>
                    {item.source} · {item.status}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>Tool-call timeline</h2>
          {trace ? (
            <ol className="timeline">
              {trace.events.map((event) => (
                <li key={event.sequence}>
                  <span className="seq">{event.sequence}</span>
                  <div>
                    <strong>{event.tool_name ?? event.event_type}</strong>
                    <p>
                      {event.service_name ?? "service"} · {event.latency_ms ?? "-"} ms · status{" "}
                      {event.status_code ?? "-"}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted">Select a trace.</p>
          )}
        </section>

        <section>
          <h2>Replays</h2>
          <ul>
            {replays.map((item) => (
              <li key={item.replay_id}>
                <button onClick={() => void loadReplay(item.replay_id)}>
                  <strong>{item.replay_id.slice(0, 8)}</strong>
                  <span>
                    {item.status}
                    {item.failure_injection ? " · inject" : " · control"} · failed {item.failed ?? 0}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {evalReport ? (
            <div className="scorecard">
              <p>
                Score <strong>{(evalReport.score * 100).toFixed(0)}%</strong> · {evalReport.passed}/
                {evalReport.step_count} passed · first fail {evalReport.first_failed_step_id ?? "none"}
              </p>
            </div>
          ) : null}
          {compareOn ? (
            <button className="primary" onClick={() => void runCompare()}>
              Compare control vs inject
            </button>
          ) : null}
          {compare ? (
            <p className="muted">
              Inject added {compare.delta_failed} failed step(s):{" "}
              {compare.treatment_only_failures.join(", ") || "none"}
            </p>
          ) : null}
        </section>
      </main>

      {replay ? (
        <section className="steps">
          <h2>Replay steps</h2>
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Step</th>
                <th>Status</th>
                <th>Injection</th>
                <th>Error</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((step) => (
                <tr key={step.step_id} className={step.status}>
                  <td>{step.step_order}</td>
                  <td>{step.step_id}</td>
                  <td>{step.status}</td>
                  <td>{step.expected_result?.injection?.kind ?? "-"}</td>
                  <td>{step.error_message ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}
    </div>
  );
}
