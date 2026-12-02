import React from "react";

const FOCUS_CHAPTERS = [
  "Quadratic Equations",
  "Arithmetic Progressions",
  "Triangles",
];

export default function ChapterSelector({ chapters, selected, onChange }) {
  const toggleChapter = (name) => {
    if (selected.includes(name)) {
      onChange(selected.filter((c) => c !== name));
    } else {
      onChange([...selected, name]);
    }
  };

  const selectFocusChapters = () => {
    onChange(chapters.filter((c) => FOCUS_CHAPTERS.includes(c.name)).map((c) => c.name));
  };

  const selectAll = () => {
    onChange(chapters.filter((c) => c.ingested).map((c) => c.name));
  };

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900">Select NCERT Chapters</h3>
          <p className="text-xs text-slate-500">
            Retrieval and validation are strictly restricted to your selected chapters.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={selectFocusChapters}
            className="px-3 py-1.5 text-xs font-medium rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border border-indigo-200"
          >
            Focus Chapters (4, 5, 6)
          </button>
          <button
            type="button"
            onClick={selectAll}
            className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200"
          >
            Select All 14
          </button>
          <button
            type="button"
            onClick={() => onChange([])}
            className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            Clear
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
        {chapters.map((ch) => {
          const isSelected = selected.includes(ch.name);
          const isFocus = FOCUS_CHAPTERS.includes(ch.name);
          return (
            <label
              key={ch.code}
              className={`flex items-start gap-2.5 p-3 rounded-lg border cursor-pointer transition ${
                isSelected
                  ? "border-indigo-500 bg-indigo-50/70"
                  : "border-slate-200 hover:border-slate-300 bg-white"
              } ${!ch.ingested ? "opacity-60" : ""}`}
            >
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => toggleChapter(ch.name)}
                className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <span className="text-xs font-semibold text-slate-500">Ch {ch.number}</span>
                  {isFocus && (
                    <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                      Focus
                    </span>
                  )}
                </div>
                <div className="text-sm font-medium text-slate-900 truncate">{ch.name}</div>
                <div className="text-[11px] text-slate-500">
                  {ch.ingested
                    ? `${ch.chunk_count} chunks · ${ch.textbook_question_count} NCERT Qs`
                    : "Not ingested yet"}
                </div>
              </div>
            </label>
          );
        })}
      </div>
    </div>
  );
}
