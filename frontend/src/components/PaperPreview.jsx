import React from "react";
import { api } from "../services/api";

export default function PaperPreview({
  paper,
  onRegenerateUnlocked,
  busyAll,
}) {
  const lockedCount = paper.questions.filter((q) => q.is_locked).length;
  const approvedCount = paper.questions.filter(
    (q) => q.validation?.overall_status === "approved"
  ).length;

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm mb-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">{paper.exam_name}</h2>
            <span
              className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                paper.marks_validated
                  ? "bg-emerald-100 text-emerald-800"
                  : "bg-amber-100 text-amber-800"
              }`}
            >
              {paper.total_marks} Marks {paper.marks_validated ? "Verified" : "Check Needed"}
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            {paper.template_name} · Difficulty: {paper.difficulty} · Chapters:{" "}
            {paper.selected_chapters.join(", ")}
          </p>
          <p className="text-xs text-slate-600 mt-0.5">
            {paper.questions.length} Questions · {approvedCount} Fully Validated · {lockedCount} Locked
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busyAll || paper.questions.length === 0}
            onClick={onRegenerateUnlocked}
            className="px-4 py-2 rounded-lg bg-amber-500 text-white text-xs font-semibold hover:bg-amber-600 disabled:opacity-50"
          >
            {busyAll ? "Regenerating..." : `Regenerate All Unlocked (${paper.questions.length - lockedCount})`}
          </button>
          <a
            href={api.exportUrl(paper.paper_id, "question_paper")}
            target="_blank"
            rel="noreferrer"
            className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700"
          >
            Download Question Paper PDF
          </a>
          <a
            href={api.exportUrl(paper.paper_id, "answer_key")}
            target="_blank"
            rel="noreferrer"
            className="px-4 py-2 rounded-lg bg-slate-800 text-white text-xs font-semibold hover:bg-slate-900"
          >
            Download Answer Key PDF
          </a>
        </div>
      </div>
    </div>
  );
}
