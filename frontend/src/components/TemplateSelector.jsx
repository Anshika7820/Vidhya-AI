import React from "react";

export default function TemplateSelector({
  templates,
  selectedId,
  onSelect,
  distribution,
  onDistributionChange,
}) {
  const activeTemplate = templates.find((t) => t.template_id === selectedId);

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <h3 className="text-base font-semibold text-slate-900 mb-1">Select Paper Template</h3>
      <p className="text-xs text-slate-500 mb-4">
        Data-driven templates enforce exact section breakdown and mark totals.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {templates.map((tpl) => {
          const active = tpl.template_id === selectedId;
          const totalQ = tpl.sections.reduce(
            (sum, s) => sum + Object.values(s.question_types || {}).reduce((a, b) => a + b, 0),
            0
          );
          return (
            <button
              key={tpl.template_id}
              type="button"
              onClick={() => onSelect(tpl)}
              className={`text-left p-4 rounded-xl border transition ${
                active
                  ? "border-indigo-600 bg-indigo-50 ring-2 ring-indigo-200"
                  : "border-slate-200 hover:border-slate-300 bg-white"
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-semibold text-slate-900 text-sm">{tpl.name}</span>
                <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-slate-900 text-white">
                  {tpl.configurable_question_count
                    ? `${(distribution.mcq || 0) + (distribution.assertion_reason || 0)}m`
                    : `${tpl.total_marks}m`}
                </span>
              </div>
              <p className="text-xs text-slate-600 line-clamp-2 mb-2">{tpl.description}</p>
              <div className="text-[11px] text-slate-500">
                {tpl.time_allowed} · {tpl.configurable_question_count ? "Custom Q count" : `${totalQ} questions`}
              </div>
            </button>
          );
        })}
      </div>

      {activeTemplate?.configurable_question_count && (
        <div className="mt-4 p-4 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-xs font-semibold text-slate-700 mb-2">
            Practice Sheet Question Distribution (1 Mark each)
          </div>
          <div className="grid grid-cols-2 gap-4 max-w-md">
            <div>
              <label className="block text-xs text-slate-600 mb-1">MCQ Count</label>
              <input
                type="number"
                min={0}
                max={40}
                value={distribution.mcq ?? 15}
                onChange={(e) =>
                  onDistributionChange({
                    ...distribution,
                    mcq: Math.max(0, parseInt(e.target.value || "0", 10)),
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-600 mb-1">Assertion-Reason Count</label>
              <input
                type="number"
                min={0}
                max={20}
                value={distribution.assertion_reason ?? 5}
                onChange={(e) =>
                  onDistributionChange({
                    ...distribution,
                    assertion_reason: Math.max(0, parseInt(e.target.value || "0", 10)),
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
