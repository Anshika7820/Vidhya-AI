import React from "react";
import PaperPreview from "../components/PaperPreview";
import QuestionCard from "../components/QuestionCard";

export default function ReviewPaper({
  paper,
  onBack,
  onLockToggle,
  onRegenerate,
  onRefine,
  onEdit,
  onDelete,
  onRegenerateUnlocked,
  busyId,
  busyAll,
}) {
  if (!paper) return null;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={onBack}
          className="px-3.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-medium hover:bg-slate-200"
        >
          &larr; Back to Dashboard
        </button>
      </div>

      <PaperPreview
        paper={paper}
        onRegenerateUnlocked={onRegenerateUnlocked}
        busyAll={busyAll}
      />

      <div className="space-y-4">
        {paper.questions.map((q, idx) => (
          <QuestionCard
            key={q.question_id}
            question={q}
            index={idx}
            onLockToggle={onLockToggle}
            onRegenerate={onRegenerate}
            onRefine={onRefine}
            onEdit={onEdit}
            onDelete={onDelete}
            busyId={busyId}
          />
        ))}
      </div>
    </div>
  );
}
