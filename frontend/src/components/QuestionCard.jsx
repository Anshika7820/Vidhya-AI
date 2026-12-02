import React, { useState } from "react";

function CheckBadge({ label, status, detail }) {
  const styles =
    status === "passed"
      ? "bg-emerald-50 text-emerald-700 border-emerald-200"
      : status === "flagged"
      ? "bg-amber-50 text-amber-800 border-amber-200"
      : "bg-rose-50 text-rose-700 border-rose-200";
  const icon = status === "passed" ? "✓" : status === "flagged" ? "!" : "✕";
  return (
    <span
      title={detail || status}
      className={`inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full border ${styles}`}
    >
      <span>{icon}</span>
      <span>{label}</span>
    </span>
  );
}

export default function QuestionCard({
  question,
  index,
  onLockToggle,
  onRegenerate,
  onRefine,
  onEdit,
  onDelete,
  busyId,
}) {
  const [refineText, setRefineText] = useState("");
  const [showSolution, setShowSolution] = useState(false);
  const [showSource, setShowSource] = useState(false);
  const [editing, setEditing] = useState(false);
  const [editText, setEditText] = useState(question.question_text);
  const [editAnswer, setEditAnswer] = useState(question.correct_answer);
  const [localError, setLocalError] = useState("");

  const isBusy = busyId === question.question_id;
  const val = question.validation;
  const details = val?.details || {};

  const statusBadge =
    val?.overall_status === "approved"
      ? "bg-emerald-100 text-emerald-800"
      : val?.overall_status === "needs_review"
      ? "bg-amber-100 text-amber-800"
      : "bg-rose-100 text-rose-800";

  const handleRefineSubmit = async (e) => {
    e.preventDefault();
    if (!refineText.trim()) return;
    setLocalError("");
    try {
      await onRefine(question.question_id, refineText.trim());
      setRefineText("");
    } catch (err) {
      setLocalError(err.message);
    }
  };

  const handleSaveEdit = async () => {
    setLocalError("");
    try {
      await onEdit(question.question_id, {
        question_text: editText,
        correct_answer: editAnswer,
      });
      setEditing(false);
    } catch (err) {
      setLocalError(err.message);
    }
  };

  return (
    <div
      className={`rounded-xl border p-5 bg-white shadow-sm transition ${
        question.is_locked ? "border-indigo-400 ring-1 ring-indigo-200" : "border-slate-200"
      }`}
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-slate-900">
            Q{index + 1} · Section {question.section} ({question.slot_id})
          </span>
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${statusBadge}`}>
            {val?.overall_status === "approved"
              ? "Validated"
              : val?.overall_status === "needs_review"
              ? "Needs Review"
              : "Validation Failed"}
          </span>
          <span className="text-xs text-slate-500">
            {question.chapter} · {question.difficulty} · {question.marks} Mark
            {question.marks !== 1 ? "s" : ""} · {question.question_type.replace("_", " ").toUpperCase()}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onLockToggle(question.question_id, !question.is_locked)}
            className={`px-3 py-1 rounded-lg text-xs font-medium border transition ${
              question.is_locked
                ? "bg-indigo-600 text-white border-indigo-600"
                : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
            }`}
          >
            {question.is_locked ? "Locked" : "Like & Lock"}
          </button>
          <button
            type="button"
            disabled={isBusy || question.is_locked}
            onClick={() => onRegenerate(question.question_id)}
            title={question.is_locked ? "Unlock before regenerating" : "Regenerate this slot"}
            className="px-3 py-1 rounded-lg text-xs font-medium bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-40"
          >
            Regenerate
          </button>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => {
              setEditText(question.question_text);
              setEditAnswer(question.correct_answer);
              setEditing(!editing);
            }}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-100 text-slate-700 hover:bg-slate-200"
          >
            {editing ? "Cancel" : "Edit"}
          </button>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => onDelete(question.question_id)}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-rose-50 text-rose-700 hover:bg-rose-100"
          >
            Delete
          </button>
        </div>
      </div>

      {/* Body or Edit Form */}
      {editing ? (
        <div className="space-y-3 mb-3">
          <textarea
            rows={3}
            value={editText}
            onChange={(e) => setEditText(e.target.value)}
            className="w-full rounded-lg border border-slate-300 p-2.5 text-sm"
          />
          <div className="flex gap-2 items-center">
            <input
              type="text"
              value={editAnswer}
              onChange={(e) => setEditAnswer(e.target.value)}
              placeholder="Correct Answer"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
            <button
              type="button"
              onClick={handleSaveEdit}
              className="px-4 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium hover:bg-indigo-700"
            >
              Save Changes
            </button>
          </div>
        </div>
      ) : (
        <div className="mb-3">
          <p className="text-sm text-slate-900 whitespace-pre-line leading-relaxed">
            {question.question_text}
          </p>

          {question.options?.length > 0 && (
            <div className="mt-2.5 grid grid-cols-1 sm:grid-cols-2 gap-1.5 pl-2">
              {question.options.map((opt, idx) => (
                <div key={idx} className="text-xs text-slate-700 bg-slate-50 rounded px-2.5 py-1.5">
                  {opt}
                </div>
              ))}
            </div>
          )}

          {question.sub_questions?.length > 0 && (
            <div className="mt-2.5 space-y-1.5 pl-3 border-l-2 border-indigo-200">
              {question.sub_questions.map((sq, idx) => (
                <div key={idx} className="text-xs text-slate-800">
                  <span className="font-semibold">{sq.label}</span> {sq.prompt}{" "}
                  <span className="text-slate-500 font-medium">[{sq.marks}m]</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Source & Validation Checks */}
      <div className="text-xs text-slate-600 mb-2.5">
        <span className="font-medium text-slate-700">Source:</span> {question.chapter},{" "}
        {question.section_ref || "N/A"}, Page {question.source_page || "N/A"}{" "}
        <span className="text-slate-400">· Concept: {question.concept_id || "N/A"}</span>
      </div>

      {val && (
        <div className="flex flex-wrap gap-1.5 mb-3">
          <CheckBadge
            label="Originality"
            status={val.originality_check}
            detail={details.originality?.reason}
          />
          <CheckBadge
            label="Unique Concept"
            status={val.duplicate_concept_check}
            detail={details.duplicate_concept?.reason}
          />
          <CheckBadge
            label="Chapter"
            status={val.chapter_check}
            detail={details.chapter?.reason}
          />
          <CheckBadge
            label="Marks"
            status={val.marks_check}
            detail={details.marks?.reason}
          />
          <CheckBadge
            label="Answer Verified"
            status={val.answer_check}
            detail={details.answer?.reason}
          />
          <CheckBadge
            label="Source Grounded"
            status={val.source_check}
            detail={details.source?.reason}
          />
        </div>
      )}

      {/* Failure diagnostic banner when rejected */}
      {val?.overall_status === "rejected" && (
        <div className="mb-3 p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-800">
          <strong>Validation issue detected:</strong>{" "}
          {Object.entries(details)
            .filter(([, v]) => v?.status === "failed")
            .map(([k, v]) => `${k}: ${v?.reason}`)
            .join(" | ")}
        </div>
      )}

      {/* Solution, Marking Scheme & Source Passage toggles */}
      <div className="mb-3">
        <div className="flex flex-wrap gap-4">
          <button
            type="button"
            onClick={() => setShowSolution(!showSolution)}
            className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
          >
            {showSolution ? "Hide Answer Key & Marking Scheme" : "View Answer Key & Marking Scheme"}
          </button>
          {question.source_excerpt && (
            <button
              type="button"
              onClick={() => setShowSource(!showSource)}
              className="text-xs font-medium text-slate-600 hover:text-slate-900"
            >
              {showSource ? "Hide Source Passage" : "View Source Passage"}
            </button>
          )}
        </div>
        {showSource && question.source_excerpt && (
          <div className="mt-2 p-3 rounded-lg bg-amber-50/50 border border-amber-200 text-xs text-slate-700">
            <div className="font-semibold text-slate-800 mb-1">
              Retrieved NCERT Passage ({question.chapter} · {question.section_ref} · Page {question.source_page}):
            </div>
            <div className="whitespace-pre-line">{question.source_excerpt}</div>
          </div>
        )}
        {showSolution && (
          <div className="mt-2 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1.5">
            <div>
              <span className="font-semibold text-slate-800">Correct Answer:</span>{" "}
              {question.correct_answer}
            </div>
            {question.solution_steps?.length > 0 && (
              <div>
                <div className="font-semibold text-slate-800">Solution Steps:</div>
                <ol className="list-decimal pl-4 space-y-0.5 text-slate-700">
                  {question.solution_steps.map((st, idx) => (
                    <li key={idx}>{st}</li>
                  ))}
                </ol>
              </div>
            )}
            {question.marking_scheme?.length > 0 && (
              <div>
                <span className="font-semibold text-slate-800">Marking Scheme:</span>{" "}
                {question.marking_scheme.map((m) => `${m.step} (${m.marks}m)`).join(" | ")}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Refine input */}
      <form onSubmit={handleRefineSubmit} className="flex gap-2">
        <input
          type="text"
          value={refineText}
          onChange={(e) => setRefineText(e.target.value)}
          placeholder='Refine this question (e.g., "Make harder using a cricket example")'
          className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-indigo-300"
        />
        <button
          type="submit"
          disabled={isBusy || !refineText.trim()}
          className="px-3.5 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 disabled:opacity-40"
        >
          {isBusy ? "Working..." : "Refine"}
        </button>
      </form>
      {localError && <div className="mt-2 text-xs text-rose-600">{localError}</div>}
    </div>
  );
}
