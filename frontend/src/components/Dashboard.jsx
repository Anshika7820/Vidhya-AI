import React from "react";

export default function Dashboard({
  chapters,
  papers,
  onStartNew,
  onOpenPaper,
  onRunIngestion,
  ingesting,
}) {
  const ingestedCount = chapters.filter((c) => c.ingested).length;
  const totalChunks = chapters.reduce((acc, c) => acc + c.chunk_count, 0);
  const totalTbQs = chapters.reduce((acc, c) => acc + c.textbook_question_count, 0);

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            NCERT Class 10 Mathematics Question Paper Generator
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            RAG-grounded question generation with automated originality, concept uniqueness, and
            symbolic math verification.
          </p>
        </div>
        <button
          type="button"
          onClick={onStartNew}
          className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm"
        >
          + Create New Question Paper
        </button>
      </div>

      {/* Textbook Ingestion Status */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-sm font-semibold text-slate-900">
            NCERT Knowledge Base Status
          </div>
          <div className="text-xs text-slate-600 mt-1">
            {ingestedCount} / 14 chapters indexed · {totalChunks} knowledge chunks · {totalTbQs}{" "}
            protected NCERT textbook questions
          </div>
        </div>
        <button
          type="button"
          disabled={ingesting}
          onClick={onRunIngestion}
          className="px-4 py-2 rounded-lg bg-slate-100 text-slate-800 text-xs font-semibold hover:bg-slate-200 disabled:opacity-50"
        >
          {ingesting ? "Ingesting PDFs..." : "Sync / Verify Textbook Ingestion"}
        </button>
      </div>

      {/* Recent Papers */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900 mb-3">Generated Question Papers</h2>
        {papers.length === 0 ? (
          <p className="text-sm text-slate-500">
            No question papers generated yet. Click "Create New Question Paper" to start.
          </p>
        ) : (
          <div className="divide-y divide-slate-100">
            {papers.map((p) => (
              <div
                key={p.paper_id}
                className="py-3 flex flex-wrap items-center justify-between gap-2"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900">{p.exam_name}</div>
                  <div className="text-xs text-slate-500">
                    {p.template_name} · {p.total_marks} Marks · {p.difficulty} ·{" "}
                    {p.selected_chapters.join(", ")}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenPaper(p.paper_id)}
                  className="px-3.5 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 text-xs font-semibold hover:bg-indigo-100"
                >
                  Open Review Workspace
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
