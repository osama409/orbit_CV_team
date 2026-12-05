import React from 'react';
import { BookOpen, Wrench, ArrowLeftRight, Calendar, ExternalLink } from 'lucide-react';

export default function ParallelMatrixView({ data, onJumpToStage, onJumpToRoadmap }) {
  if (!data) {
    return <div className="p-8 text-center text-slate-500">جاري تحميل خريطة التوازي...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm">
        <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <ArrowLeftRight className="w-5 h-5 text-indigo-600" />
          خريطة التعلّم والتنفيذ بالتوازي (Parallel Roadmap × Project Timeline)
        </h2>
        <p className="text-sm text-slate-600 mt-1">
          الهدف: منتأخرش الشغل لحد ما نخلص الرود ماب، ومنشتغلش عشوائي. كل شهر مقسوم لمرحلتين في المشروع قصادهم وحدات الرود ماب اللي بتتطبق فوراً.
        </p>
      </div>

      {data.months.map((m) => (
        <div key={m.month} className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="bg-slate-900 text-white px-6 py-4 flex items-center gap-2.5">
            <Calendar className="w-5 h-5 text-cyan-400" />
            <h3 className="font-bold text-base">{m.title_ar}</h3>
          </div>

          <div className="divide-y divide-slate-200">
            {m.stages.map((st) => (
              <div key={st.id} className="p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Left Column: Learning Roadmap Modules */}
                <div className="lg:col-span-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-indigo-700 bg-indigo-50 px-3 py-1 rounded-full">
                      <BookOpen className="w-3.5 h-3.5" />
                      مسار التعلّم (Roadmap Modules)
                    </span>
                    <button
                      onClick={onJumpToRoadmap}
                      className="text-xs text-indigo-600 hover:underline font-semibold"
                    >
                      افتح في الرود ماب ←
                    </button>
                  </div>

                  {st.linked_modules.map((mod) => (
                    <div
                      key={mod.id}
                      className={`p-4 rounded-xl border ${
                        mod.track_type === 'core_roadmap'
                          ? 'bg-indigo-50/40 border-indigo-200/80'
                          : 'bg-cyan-50/40 border-cyan-200/80'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-white">
                              #{mod.module_code}
                            </span>
                            <span className="text-sm font-bold text-slate-900">{mod.title_ar}</span>
                            <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                              mod.track_type === 'core_roadmap'
                                ? 'bg-indigo-100 text-indigo-800'
                                : 'bg-cyan-100 text-cyan-800'
                            }`}>
                              {mod.track_type === 'core_roadmap' ? 'Core Roadmap' : 'ORBIT Systems Bridge'}
                            </span>
                          </div>
                          <div className="text-xs text-slate-500 mt-0.5">{mod.title} • {mod.week_range}</div>
                        </div>
                        <span className="text-xs font-bold text-indigo-700 shrink-0">
                          {mod.done_topics}/{mod.total_topics} ({mod.pct}%)
                        </span>
                      </div>

                      <p className="text-xs text-slate-700 mt-2 bg-white/80 rounded-lg p-2 border border-slate-200/70">
                        <strong className="text-indigo-700">الربط العملي:</strong> {mod.parallel_note_ar}
                      </p>

                      {mod.resources?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 mt-2">
                          {mod.resources.map((r, i) => (
                            <a
                              key={i}
                              href={r.url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-[11px] px-2 py-1 rounded-lg bg-white border border-slate-200 text-indigo-700 hover:border-indigo-400"
                            >
                              {r.label}
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* Right Column: Project Stage & Tasks */}
                <div className="lg:col-span-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700 bg-emerald-50 px-3 py-1 rounded-full">
                      <Wrench className="w-3.5 h-3.5" />
                      مسار التنفيذ (Stage {st.stage_number} • {st.week_range})
                    </span>
                    <button
                      onClick={onJumpToStage}
                      className="text-xs text-emerald-700 hover:underline font-semibold"
                    >
                      افتح في المشروع ←
                    </button>
                  </div>

                  <div className="p-4 rounded-xl bg-emerald-50/40 border border-emerald-200/80 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <h4 className="font-bold text-slate-900 text-sm">{st.title_ar}</h4>
                        <p className="text-xs text-slate-600 mt-0.5">{st.objective_ar}</p>
                      </div>
                      <div className="text-left shrink-0">
                        <div className="text-lg font-bold text-emerald-700">{st.progress_pct}%</div>
                        <div className="text-[10px] text-slate-500">وزن المرحلة: {st.weight_pct}%</div>
                      </div>
                    </div>

                    <div className="space-y-2">
                      {st.tasks.map((t) => (
                        <div key={t.id} className="bg-white rounded-lg p-2.5 border border-slate-200 flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <div className="text-xs font-bold text-slate-800">
                              <span className="font-mono text-indigo-600 ml-1.5">{t.code}</span>
                              {t.title_ar}
                            </div>
                            <div className="text-[11px] text-slate-500 mt-0.5">
                              {t.squad_label_ar} • المسؤول الفردي: {t.owner_arabic_name}
                            </div>
                          </div>
                          <span className={`text-xs font-bold px-2 py-0.5 rounded-full shrink-0 ${
                            t.progress_pct === 100
                              ? 'bg-emerald-100 text-emerald-800'
                              : t.progress_pct > 0
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-slate-100 text-slate-600'
                          }`}>
                            {t.progress_pct}%
                          </span>
                        </div>
                      ))}
                    </div>

                    <div className="text-[11px] text-emerald-900 bg-emerald-100/70 rounded-lg px-3 py-1.5">
                      <strong>معيار القبول (Gate KPI):</strong> {st.acceptance_kpi}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
