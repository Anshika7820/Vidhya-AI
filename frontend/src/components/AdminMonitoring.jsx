import React, { useEffect, useState } from "react";
import { api } from "../services/api";

const TABS = [
  { id: "overview", label: "System Overview" },
  { id: "sources", label: "NCERT Sources & Auto-Fetch" },
  { id: "history", label: "Ingestion History" },
  { id: "vectordb", label: "Vector DB & Embeddings" },
  { id: "ai", label: "AI Connectivity" },
  { id: "traces", label: "RAG Retrieval Traces" },
  { id: "eval", label: "Retrieval & Generation Eval" },
  { id: "validation", label: "Math & Security" },
  { id: "reports", label: "Test Reports" },
];

function MetricCard({ title, value, subtitle, tone = "slate" }) {
  const colors =
    tone === "emerald"
      ? "border-emerald-200 bg-emerald-50/50"
      : tone === "amber"
      ? "border-amber-200 bg-amber-50/50"
      : tone === "rose"
      ? "border-rose-200 bg-rose-50/50"
      : "border-slate-200 bg-white";
  return (
    <div className={`rounded-xl border p-4 shadow-sm ${colors}`}>
      <div className="text-xs font-medium text-slate-500">{title}</div>
      <div className="text-xl font-bold text-slate-900 mt-1">{value ?? "—"}</div>
      {subtitle && <div className="text-[11px] text-slate-500 mt-0.5">{subtitle}</div>}
    </div>
  );
}

export default function AdminMonitoring() {
  const [tab, setTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [sources, setSources] = useState([]);
  const [history, setHistory] = useState([]);
  const [vectorDb, setVectorDb] = useState(null);
  const [aiHealth, setAiHealth] = useState(null);
  const [aiCheckResult, setAiCheckResult] = useState(null);
  const [traces, setTraces] = useState([]);
  const [selectedTrace, setSelectedTrace] = useState(null);
  const [retrievalEval, setRetrievalEval] = useState(null);
  const [scenariosEval, setScenariosEval] = useState(null);
  const [validationEval, setValidationEval] = useState(null);
  const [securityEval, setSecurityEval] = useState(null);
  const [reports, setReports] = useState([]);
  const [busyAction, setBusyAction] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  const loadAll = async () => {
    try {
      const [ov, src, hist, vdb, aih, tr, rep] = await Promise.all([
        api.adminOverview(),
        api.adminNcertSources(),
        api.adminIngestionHistory(),
        api.adminVectorDb(),
        api.adminAiHealth(),
        api.adminTraces(50),
        api.adminTestReports(),
      ]);
      setOverview(ov);
      setSources(src);
      setHistory(hist);
      setVectorDb(vdb);
      setAiHealth(aih);
      setTraces(tr);
      if (tr.length > 0 && !selectedTrace) setSelectedTrace(tr[0]);
      setReports(rep);
    } catch (err) {
      setErrorMsg(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const runAction = async (name, fn, onSuccess) => {
    setBusyAction(name);
    setErrorMsg("");
    setStatusMsg("");
    try {
      const data = await fn();
      if (onSuccess) onSuccess(data);
      await loadAll();
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusyAction("");
    }
  };

  const exportLatestReport = () => {
    const payload = {
      generated_at: new Date().toISOString(),
      overview,
      ai_health: aiHealth,
      retrieval_eval: retrievalEval,
      scenarios_eval: scenariosEval,
      validation_eval: validationEval,
      security_eval: securityEval,
      latest_test_report: reports[0] || null,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "vidhya_system_test_report.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Admin — AI &amp; RAG Monitoring</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Live database metrics, NCERT auto-fetching, retrieval trace provenance, and automated QA.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!!busyAction}
            onClick={() =>
              runAction("fetch", () => api.adminNcertFetch(false), (d) =>
                setStatusMsg(`Auto-fetch complete: ${d.chapters_updated} updated, ${d.chapters_skipped} unchanged.`)
              )
            }
            className="px-3.5 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
          >
            {busyAction === "fetch" ? "Fetching NCERT..." : "Fetch NCERT Chapters"}
          </button>
          <button
            type="button"
            disabled={!!busyAction}
            onClick={() =>
              runAction("tests", api.adminRunTests, (d) =>
                setStatusMsg(`Pytest complete: ${d.passed_tests}/${d.total_tests} passed in ${d.execution_time_s}s.`)
              )
            }
            className="px-3.5 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
          >
            {busyAction === "tests" ? "Running Tests..." : "Run Complete Test Suite"}
          </button>
          <button
            type="button"
            onClick={exportLatestReport}
            className="px-3.5 py-2 rounded-lg bg-slate-100 text-slate-800 text-xs font-semibold hover:bg-slate-200"
          >
            Export Testing Report
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-700">
          {errorMsg}
        </div>
      )}

      {/* Sub-navigation Tabs */}
      <div className="flex flex-wrap gap-1.5 bg-white p-2 rounded-xl border border-slate-200">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              tab === t.id ? "bg-indigo-600 text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* TAB: OVERVIEW */}
      {tab === "overview" && overview && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
            <MetricCard title="Total Chapters" value={overview.total_chapters} />
            <MetricCard
              title="Indexed Chapters"
              value={`${overview.indexed_chapters}/${overview.total_chapters}`}
              tone={overview.indexed_chapters === 14 ? "emerald" : "amber"}
            />
            <MetricCard title="Extracted Pages" value={overview.total_extracted_pages} />
            <MetricCard title="Knowledge Chunks" value={overview.total_chunks} />
            <MetricCard title="Protected NCERT Qs" value={overview.total_textbook_questions} />
            <MetricCard title="Total Embeddings" value={overview.embedding_count} />
            <MetricCard
              title="Vector Database Health"
              value={overview.vector_database_health}
              tone={overview.vector_database_health === "Healthy" ? "emerald" : "rose"}
            />
            <MetricCard
              title="AI Connectivity"
              value={overview.ai_connectivity}
              tone={overview.ai_connectivity === "CONNECTED" ? "emerald" : "amber"}
            />
            <MetricCard title="Successful Generations" value={overview.successful_generations} tone="emerald" />
            <MetricCard title="Failed Generations" value={overview.failed_generations} />
            <MetricCard
              title="Trace Context Pass Rate"
              value={overview.retrieval_success_rate != null ? `${overview.retrieval_success_rate}%` : "No traces yet"}
            />
            <MetricCard title="Validation Failures" value={overview.validation_failure_count} />
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => runAction("ingest", () => api.runIngestion(false), () => setStatusMsg("Ingestion verified."))}
              className="px-3 py-1.5 rounded-lg bg-slate-100 text-xs font-semibold hover:bg-slate-200"
            >
              Run Ingestion
            </button>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() =>
                runAction("ret_eval", api.adminEvalRetrieval, (d) => {
                  setRetrievalEval(d);
                  setTab("eval");
                })
              }
              className="px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
            >
              Run Retrieval Tests
            </button>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() =>
                runAction("scen_eval", api.adminEvalScenarios, (d) => {
                  setScenariosEval(d);
                  setTab("eval");
                })
              }
              className="px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
            >
              Run 10 RAG Scenarios
            </button>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() =>
                runAction("val_eval", api.adminEvalValidation, (d) => {
                  setValidationEval(d);
                  setTab("validation");
                })
              }
              className="px-3 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
            >
              Run Validation Tests
            </button>
          </div>
        </div>
      )}

      {/* TAB: NCERT SOURCES */}
      {tab === "sources" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-slate-900">
              Official NCERT Class X Mathematics Chapter Status
            </h2>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() =>
                runAction("fetch_force", () => api.adminNcertFetch(true), (d) =>
                  setStatusMsg(`Re-checked all 14 official NCERT chapters (${d.status}).`)
                )
              }
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
            >
              Force Check Official Portal
            </button>
          </div>
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3">Chapter</th>
                <th className="py-2 pr-3">Source URL</th>
                <th className="py-2 pr-3">Edition</th>
                <th className="py-2 pr-3">Hash</th>
                <th className="py-2 pr-3">Pipeline (D / E / C / V / I)</th>
                <th className="py-2 pr-3">Counts</th>
                <th className="py-2 pr-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sources.map((s) => (
                <tr key={s.code}>
                  <td className="py-2.5 pr-3 font-medium text-slate-900">
                    {s.chapter_number}. {s.chapter}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-500 truncate max-w-[200px]">{s.source_url}</td>
                  <td className="py-2.5 pr-3 text-slate-600">{s.edition}</td>
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-500">
                    {s.file_hash ? `${s.file_hash.slice(0, 10)}...` : "—"}
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className="font-mono text-[11px]">
                      {s.downloaded ? "✓" : "✕"} / {s.extracted ? "✓" : "✕"} / {s.chunked ? "✓" : "✕"} /{" "}
                      {s.embedded ? "✓" : "✕"} /{" "}
                      <strong className={s.indexed ? "text-emerald-700" : "text-rose-700"}>
                        {s.indexed ? "Indexed" : "Missing"}
                      </strong>
                    </span>
                    {s.error_message && (
                      <div className="text-[10px] text-rose-600">{s.error_message}</div>
                    )}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-600">
                    {s.chunk_count} chunks · {s.question_count} Qs
                  </td>
                  <td className="py-2.5 pr-3">
                    <button
                      type="button"
                      disabled={!!busyAction}
                      onClick={() =>
                        runAction(`rebuild_${s.code}`, () => api.adminRebuildChapter(s.code), () =>
                          setStatusMsg(`Rebuilt index for ${s.chapter}.`)
                        )
                      }
                      className="px-2.5 py-1 rounded bg-slate-100 hover:bg-slate-200 text-[11px] font-medium"
                    >
                      Rebuild
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* TAB: INGESTION HISTORY */}
      {tab === "history" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
          <h2 className="text-sm font-bold text-slate-900 mb-3">Ingestion Audit History</h2>
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3">Run ID</th>
                <th className="py-2 pr-3">Trigger</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Checked / Updated / Skipped</th>
                <th className="py-2 pr-3">Chunks / Qs</th>
                <th className="py-2 pr-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.history_id}>
                  <td className="py-2 pr-3 font-mono">{h.history_id}</td>
                  <td className="py-2 pr-3">{h.trigger_source}</td>
                  <td className="py-2 pr-3 font-semibold">{h.status}</td>
                  <td className="py-2 pr-3">
                    {h.chapters_checked} / {h.chapters_updated} / {h.chapters_skipped}
                  </td>
                  <td className="py-2 pr-3">
                    {h.chunks_created} / {h.questions_extracted}
                  </td>
                  <td className="py-2 pr-3 text-slate-500">{h.started_at}</td>
                </tr>
              ))}
              {history.length === 0 && (
                <tr>
                  <td colSpan={6} className="py-4 text-slate-500">
                    No ingestion runs recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* TAB: VECTOR DB */}
      {tab === "vectordb" && vectorDb && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {vectorDb.collections.map((c) => (
              <MetricCard
                key={c.name}
                title={c.name}
                value={c.count}
                subtitle={`Status: ${c.status}`}
                tone={c.status === "Healthy" ? "emerald" : "rose"}
              />
            ))}
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Per-Chapter SQLite vs ChromaDB Verification
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
              {vectorDb.chapters.map((ch) => (
                <div key={ch.chapter} className="p-2.5 rounded-lg border border-slate-200 flex justify-between">
                  <span className="font-medium truncate mr-2">{ch.chapter}</span>
                  <span className={ch.verified ? "text-emerald-700 font-semibold" : "text-rose-700"}>
                    {ch.embedded_count} vecs
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB: AI CONNECTIVITY */}
      {tab === "ai" && aiHealth && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Server-Side AI Connectivity</h2>
              <p className="text-xs text-slate-500">
                Provider names, model identifiers, and credentials remain strictly hidden on the server.
              </p>
            </div>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => runAction("ai_check", api.adminAiHealthCheck, setAiCheckResult)}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
            >
              {busyAction === "ai_check" ? "Checking..." : "Test Live Connectivity"}
            </button>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <MetricCard title="AI Configured" value={aiHealth.ai_configured ? "Yes" : "No"} />
            <MetricCard
              title="Connection Status"
              value={aiHealth.connection_status}
              tone={aiHealth.connection_status === "CONNECTED" ? "emerald" : "amber"}
            />
            <MetricCard title="Avg Latency" value={`${aiHealth.average_response_time_ms} ms`} />
            <MetricCard title="Live Success Rate" value={`${aiHealth.generation_success_rate}%`} />
            <MetricCard title="Live Requests" value={aiHealth.live_request_count} />
            <MetricCard title="Mock Test Requests" value={aiHealth.mock_request_count} />
            <MetricCard title="Error Count" value={aiHealth.error_count} />
            <MetricCard
              title="Last Successful Request"
              value={aiHealth.last_successful_request ? aiHealth.last_successful_request.slice(0, 19) : "None"}
            />
          </div>

          {aiCheckResult && (
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <strong>Latest Check:</strong> {aiCheckResult.connection_status} — {aiCheckResult.message} (
              {aiCheckResult.latency_ms} ms)
            </div>
          )}
        </div>
      )}

      {/* TAB: RAG TRACES */}
      {tab === "traces" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm max-h-[560px] overflow-y-auto space-y-2">
            <h2 className="text-sm font-bold text-slate-900 mb-2">
              Recorded Retrieval Traces ({traces.length})
            </h2>
            {traces.length === 0 && (
              <p className="text-xs text-slate-500">
                Generate a paper or question to record live RAG retrieval traces.
              </p>
            )}
            {traces.map((t) => (
              <button
                key={t.trace_id}
                type="button"
                onClick={() => setSelectedTrace(t)}
                className={`w-full text-left p-3 rounded-lg border text-xs transition ${
                  selectedTrace?.trace_id === t.trace_id
                    ? "border-indigo-500 bg-indigo-50"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex justify-between font-semibold text-slate-900">
                  <span>
                    {t.trace_id} · {t.slot_id} ({t.operation})
                  </span>
                  <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-slate-200">
                    {t.generation_mode}
                  </span>
                </div>
                <div className="text-slate-600 truncate mt-1">{t.retrieval_query}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">
                  Chunks: {t.retrieved_chunks.length} · Context Passed:{" "}
                  {t.context_passed_to_ai ? "Yes" : "No"} · {t.latency_ms} ms
                </div>
              </button>
            ))}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900">Trace Provenance Inspector</h2>
            {!selectedTrace ? (
              <p className="text-xs text-slate-500">Select a trace on the left to inspect its RAG provenance.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div>
                  <span className="font-semibold">Selected Chapters:</span>{" "}
                  {selectedTrace.selected_chapters.join(", ")}
                </div>
                <div>
                  <span className="font-semibold">Retrieval Query:</span> {selectedTrace.retrieval_query}
                </div>
                <div>
                  <span className="font-semibold">Source Chunk IDs:</span>{" "}
                  {selectedTrace.source_chunk_ids.join(", ") || "None"}
                </div>
                <div>
                  <div className="font-semibold mb-1">Retrieved NCERT Passages:</div>
                  <div className="space-y-2 max-h-60 overflow-y-auto">
                    {selectedTrace.retrieved_chunks.map((c) => (
                      <div key={c.chunk_id} className="p-2.5 rounded bg-slate-50 border border-slate-200">
                        <div className="font-semibold text-slate-800">
                          {c.chapter} · {c.section} · Page {c.page} (score: {c.score})
                        </div>
                        <div className="text-slate-600 mt-1">{c.excerpt}</div>
                      </div>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="font-semibold mb-1">Validation Results:</div>
                  <pre className="p-2.5 rounded bg-slate-900 text-slate-100 text-[11px] overflow-x-auto">
                    {JSON.stringify(selectedTrace.validation_summary, null, 2)}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: RETRIEVAL & GENERATION EVAL */}
      {tab === "eval" && (
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-slate-900">
                15-Query Gold Retrieval Benchmark (Strategy A vs Strategy B)
              </h2>
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => runAction("ret_eval", api.adminEvalRetrieval, setRetrievalEval)}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
              >
                {busyAction === "ret_eval" ? "Running..." : "Run Retrieval Benchmark"}
              </button>
            </div>
            {retrievalEval && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                {[retrievalEval.strategy_A, retrievalEval.strategy_B].map((st) => (
                  <div key={st.strategy} className="p-4 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
                    <div className="font-bold text-sm">
                      Strategy {st.strategy} ({st.strategy === "A" ? "300 tokens / 50 overlap" : "500 tokens / 100 overlap"})
                    </div>
                    <div>Recall@5: <strong>{st.recall_at_5}</strong> ({st.correct_page_rate}%)</div>
                    <div>Mean Reciprocal Rank (MRR): <strong>{st.mrr}</strong></div>
                    <div>Chapter-Filtering Accuracy: <strong>{st.chapter_filtering_accuracy}%</strong></div>
                    <div>Source Reference Completeness: <strong>{st.source_reference_rate}%</strong></div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-slate-900">10 Grounded RAG &amp; Generation Scenarios</h2>
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => runAction("scen_eval", api.adminEvalScenarios, setScenariosEval)}
                className="px-3.5 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
              >
                {busyAction === "scen_eval" ? "Running..." : "Run All 10 Scenarios"}
              </button>
            </div>
            {scenariosEval && (
              <div className="space-y-2 text-xs">
                <div className="font-semibold text-emerald-700">
                  Passed {scenariosEval.passed} / {scenariosEval.total} Scenarios
                </div>
                {scenariosEval.scenarios.map((s) => (
                  <div key={s.id} className="p-2.5 rounded-lg border border-slate-200 flex justify-between gap-3">
                    <div>
                      <span className="font-semibold">{s.id}:</span> {s.title}
                      <div className="text-slate-500 text-[11px]">{s.detail}</div>
                    </div>
                    <span className={s.passed ? "text-emerald-700 font-bold" : "text-rose-700 font-bold"}>
                      {s.passed ? "PASS" : "FAIL"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: MATH & SECURITY */}
      {tab === "validation" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <div className="flex justify-between items-center">
              <h2 className="text-sm font-bold text-slate-900">Originality &amp; SymPy Math Verification</h2>
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => runAction("val_eval", api.adminEvalValidation, setValidationEval)}
                className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
              >
                Run Benchmark
              </button>
            </div>
            {validationEval && (
              <div className="text-xs space-y-2">
                <div>
                  Copies Caught:{" "}
                  <strong>
                    {validationEval.copy_detection.copies_caught}/
                    {validationEval.copy_detection.copies_total}
                  </strong>{" "}
                  | False Positives:{" "}
                  <strong>
                    {validationEval.copy_detection.false_positives}/
                    {validationEval.copy_detection.new_total}
                  </strong>
                </div>
                {validationEval.sympy_checks.map((m) => (
                  <div key={m.name} className="p-2 rounded bg-slate-50 border border-slate-200 flex justify-between">
                    <span>{m.name}</span>
                    <span className="font-semibold uppercase">{m.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <div className="flex justify-between items-center">
              <h2 className="text-sm font-bold text-slate-900">Prompt Injection &amp; Model Leak Checks</h2>
              <button
                type="button"
                disabled={!!busyAction}
                onClick={() => runAction("sec_eval", api.adminEvalSecurity, setSecurityEval)}
                className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-semibold"
              >
                Run Security Tests
              </button>
            </div>
            {securityEval && (
              <div className="text-xs space-y-1.5">
                <div className="font-semibold text-emerald-700">
                  Passed {securityEval.passed} / {securityEval.total} Security Checks
                </div>
                {securityEval.tests.map((t, i) => (
                  <div key={i} className="p-2 rounded bg-slate-50 border border-slate-200 flex justify-between">
                    <span className="truncate mr-2">{t.probe}</span>
                    <span className={t.blocked && !t.leaked ? "text-emerald-700 font-bold" : "text-rose-700 font-bold"}>
                      {t.blocked && !t.leaked ? "BLOCKED" : "FAIL"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: TEST REPORTS */}
      {tab === "reports" && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex justify-between items-center">
            <h2 className="text-sm font-bold text-slate-900">Executed Automated Test Reports</h2>
            <button
              type="button"
              disabled={!!busyAction}
              onClick={() => runAction("tests", api.adminRunTests)}
              className="px-3.5 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-semibold"
            >
              {busyAction === "tests" ? "Executing Pytest..." : "Run Pytest Now"}
            </button>
          </div>
          {reports.map((r) => (
            <div key={r.report_id} className="p-4 rounded-lg border border-slate-200 bg-slate-50 text-xs space-y-2">
              <div className="flex flex-wrap justify-between font-bold">
                <span>
                  {r.report_id} · {r.suite_name}
                </span>
                <span>
                  Total: {r.total_tests} | Passed: {r.passed_tests} | Failed: {r.failed_tests} | Skipped:{" "}
                  {r.skipped_tests} ({r.execution_time_s}s)
                </span>
              </div>
              {r.summary?.output_tail && (
                <pre className="p-2.5 rounded bg-slate-900 text-slate-100 text-[11px] overflow-x-auto max-h-48">
                  {r.summary.output_tail}
                </pre>
              )}
            </div>
          ))}
          {reports.length === 0 && (
            <p className="text-xs text-slate-500">
              No test reports recorded yet. Click "Run Pytest Now" to execute the live suite.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
