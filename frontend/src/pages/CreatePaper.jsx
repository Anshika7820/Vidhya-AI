import React, { useState } from "react";
import ChapterSelector from "../components/ChapterSelector";
import TemplateSelector from "../components/TemplateSelector";

export default function CreatePaper({
  chapters,
  templates,
  onCreateAndGenerate,
  onBack,
  generating,
}) {
  const [selectedTemplateId, setSelectedTemplateId] = useState(
    templates[0]?.template_id || "cbse_board"
  );
  const [selectedChapters, setSelectedChapters] = useState([
    "Quadratic Equations",
    "Arithmetic Progressions",
    "Triangles",
  ]);
  const [difficulty, setDifficulty] = useState("Medium");
  const [schoolName, setSchoolName] = useState("Vidhya Public School");
  const [examName, setExamName] = useState("Pre-Board Mathematics Examination");
  const [distribution, setDistribution] = useState({ mcq: 15, assertion_reason: 5 });
  const [error, setError] = useState("");

  const activeTemplate = templates.find((t) => t.template_id === selectedTemplateId);
  const unindexedSelected = selectedChapters.filter((name) => {
    const ch = chapters.find((item) => item.name === name);
    return !ch || !ch.ingested;
  });

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (selectedChapters.length === 0) {
      setError("Please select at least one NCERT chapter.");
      return;
    }
    setError("");
    try {
      await onCreateAndGenerate({
        template_id: selectedTemplateId,
        selected_chapters: selectedChapters,
        difficulty,
        school_name: schoolName,
        exam_name: examName,
        distribution: activeTemplate?.configurable_question_count ? distribution : null,
      });
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Configure New Question Paper</h1>
          <p className="text-xs text-slate-500">
            Choose template, target NCERT chapters, and difficulty level.
          </p>
        </div>
        <button
          type="button"
          onClick={onBack}
          className="px-3.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-medium hover:bg-slate-200"
        >
          Back to Dashboard
        </button>
      </div>

      {/* Metadata & Difficulty */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            School Name (Optional)
          </label>
          <input
            type="text"
            value={schoolName}
            onChange={(e) => setSchoolName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Examination Title
          </label>
          <input
            type="text"
            value={examName}
            onChange={(e) => setExamName(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            Difficulty Level
          </label>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="Easy">Easy</option>
            <option value="Medium">Medium</option>
            <option value="Hard">Hard</option>
            <option value="Mixed">Mixed</option>
          </select>
        </div>
      </div>

      <TemplateSelector
        templates={templates}
        selectedId={selectedTemplateId}
        onSelect={(tpl) => setSelectedTemplateId(tpl.template_id)}
        distribution={distribution}
        onDistributionChange={setDistribution}
      />

      <ChapterSelector
        chapters={chapters}
        selected={selectedChapters}
        onChange={setSelectedChapters}
      />

      {unindexedSelected.length > 0 && (
        <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
          Selected chapter(s) not indexed yet: <strong>{unindexedSelected.join(", ")}</strong>. Wait
          for textbook indexing to finish or click <strong>Sync / Verify Textbook Ingestion</strong>{" "}
          on the Dashboard first so questions can be grounded in NCERT passages.
        </div>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="flex justify-end gap-3">
        <button
          type="submit"
          disabled={generating}
          className="px-6 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-50 shadow-sm"
        >
          {generating ? "Retrieving NCERT Passages & Validating..." : "Generate Validated Question Paper"}
        </button>
      </div>
    </form>
  );
}
