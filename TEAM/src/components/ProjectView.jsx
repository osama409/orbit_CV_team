import React, { useState } from 'react';
import {
  Layers, Users, Link2, ExternalLink, MessageSquare, Send,
  ShieldCheck, CheckCircle2, ChevronDown, ChevronUp
} from 'lucide-react';
import { api } from '../api';

const TASK_STATUS_LABEL = {
  todo: { label: 'لم يبدأ', cls: 'bg-slate-100 text-slate-700' },
  in_progress: { label: 'قيد التنفيذ', cls: 'bg-blue-100 text-blue-800' },
  in_review: { label: 'بانتظار المراجعة', cls: 'bg-amber-100 text-amber-800' },
  done: { label: 'مكتمل ✓', cls: 'bg-emerald-100 text-emerald-800' },
};

const SUB_STATUS_META = {
  pending: { label: 'قيد مراجعة البشمهندسة', cls: 'bg-amber-100 text-amber-800' },
  approved: { label: 'معتمد ✓', cls: 'bg-emerald-100 text-emerald-800' },
  needs_revision: { label: 'مطلوب تعديل', cls: 'bg-rose-100 text-rose-800' },
};

export default function ProjectView({ currentUser, data, onRefresh }) {
  const [expandedStages, setExpandedStages] = useState({ 1: true, 2: true });
  const [linkForms, setLinkForms] = useState({});
  const [openComments, setOpenComments] = useState({});
  const [commentDraft, setCommentDraft] = useState({});
  const [reviewComments, setReviewComments] = useState({});
  const [busyKey, setBusyKey] = useState('');

  if (!data) {
    return <div className="p-8 text-center text-slate-500">جاري تحميل مراحل المشروع...</div>;
  }

  const { overview, stages } = data;
  const isInstructor = currentUser.role === 'instructor';

  function toggleStage(stageNum) {
    setExpandedStages((prev) => ({ ...prev, [stageNum]: !prev[stageNum] }));
  }

  async function updateProgress(taskId, payload) {
    setBusyKey(`prog-${taskId}`);
    try {
      await api.updateTaskProgress(taskId, payload);
      await onRefresh();
    } finally {
      setBusyKey('');
    }
  }

  async function submitLink(taskId) {
    const form = linkForms[taskId];
    if (!form || !form.link_url?.trim()) return;
    setBusyKey(`sub-${taskId}`);
    try {
      await api.submitTaskLink(taskId, {
        link_url: form.link_url.trim(),
        link_type: form.link_type || 'github',
        note: form.note || '',
      });
      setLinkForms((prev) => {
        const c = { ...prev };
        delete c[taskId];
        return c;
      });
      await onRefresh();
    } finally {
      setBusyKey('');
    }
  }

  async function handleReviewSubmission(subId, reviewStatus) {
    setBusyKey(`rev-${subId}`);
    try {
      await api.reviewSubmission(subId, {
        review_status: reviewStatus,
        instructor_comment: reviewComments[subId] || '',
      });
      await onRefresh();
    } finally {
      setBusyKey('');
    }
  }

  async function postComment(taskId) {
    const body = (commentDraft[taskId] || '').trim();
    if (!body) return;
    setBusyKey(`cmt-${taskId}`);
    try {
      await api.createComment({
        target_type: 'task',
        target_id: taskId,
        body,
      });
      setCommentDraft((prev) => ({ ...prev, [taskId]: '' }));
      await onRefresh();
    } finally {
      setBusyKey('');
    }
  }

  return (
    <div className="space-y-6">
      {/* Unified One-Team Header */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <Layers className="w-5 h-5 text-emerald-600" />
              مراحل مشروع ORBIT CV (6 Stages على 3 شهور — عمل جماعي موحّد)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              كلنا الـ 7 مهندسين شغالين سوا في نفس الحاجة خطوة بخطوة: نجمع الداتا والتستات سوا، ننفذ ونراجع كود بعض على GitHub، ونرفع الروابط تحت كل خطوة لمراجعة م. أسماء.
            </p>
          </div>

          <div className="px-4 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-800 text-xs font-bold flex items-center gap-2 self-start shrink-0">
            <Users className="w-4 h-4 text-indigo-600" />
            فريق واحد: كلنا الـ 7 معاً
          </div>
        </div>

        {/* Unified Progress Summary Bar */}
        <div className="bg-slate-50 rounded-xl p-4 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex-1">
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-bold text-slate-800">التقدم الكلي للمشروع ({overview.done_tasks} من {overview.total_tasks} خطوة مكتملة)</span>
              <span className="font-bold text-emerald-700">{overview.overall_progress_pct}%</span>
            </div>
            <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
              <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${overview.overall_progress_pct}%` }} />
            </div>
          </div>
          <div className="text-xs text-slate-600 shrink-0">
            أسامة • مرشد • أروى • هند • سامي • عبدالحميد • روان
          </div>
        </div>
      </div>

      {/* Sequential Stages 1 -> 6 */}
      <div className="space-y-4">
        {stages.map((st) => {
          const isOpen = !!expandedStages[st.stage_number];

          return (
            <div key={st.id} className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <button
                type="button"
                onClick={() => toggleStage(st.stage_number)}
                className="w-full p-5 text-right hover:bg-slate-50/70 transition flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2.5 py-0.5 rounded-lg bg-emerald-600 text-white text-xs font-bold">
                      Stage {st.stage_number}
                    </span>
                    <h3 className="font-bold text-base text-slate-900">{st.title_ar}</h3>
                    <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-medium">
                      {st.month_label} • {st.week_range}
                    </span>
                    <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 font-semibold">
                      الوزن: {st.weight_pct}%
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{st.objective_ar}</p>
                </div>

                <div className="flex items-center gap-4 shrink-0">
                  <div className="w-40">
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-500">{st.done_tasks}/{st.total_tasks} خطوات</span>
                      <span className="font-bold text-emerald-700">{st.progress_pct}%</span>
                    </div>
                    <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${st.progress_pct}%` }} />
                    </div>
                  </div>
                  {isOpen ? <ChevronUp className="w-5 h-5 text-slate-400" /> : <ChevronDown className="w-5 h-5 text-slate-400" />}
                </div>
              </button>

              {isOpen && (
                <div className="border-t border-slate-200 p-5 bg-slate-50/40 space-y-4">
                  <div className="bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-2.5 text-xs text-emerald-950 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    <span><strong>معيار إغلاق المرحلة (Gate KPI):</strong> {st.acceptance_kpi}</span>
                  </div>

                  {/* Unified Step-by-Step Collaborative Tasks */}
                  <div className="space-y-4">
                    {st.tasks.map((task) => {
                      const statusMeta = TASK_STATUS_LABEL[task.status] || TASK_STATUS_LABEL.todo;
                      const linkForm = linkForms[task.id];
                      const showComments = !!openComments[task.id];

                      return (
                        <div key={task.id} className="bg-white rounded-xl border border-slate-200 p-4 md:p-5 space-y-4 shadow-sm">
                          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                            <div className="space-y-1.5 flex-1">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="px-2 py-0.5 rounded bg-slate-900 text-white font-mono text-xs font-bold">
                                  {task.code}
                                </span>
                                <h4 className="font-bold text-slate-900 text-sm">{task.title_ar}</h4>
                                <span className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold ${statusMeta.cls}`}>
                                  {statusMeta.label}
                                </span>
                                <span className="text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                                  وزن {task.weight_pct}%
                                </span>
                              </div>
                              <p className="text-xs text-slate-600 leading-relaxed">{task.description_ar}</p>

                              <div className="flex flex-wrap items-center gap-2 pt-1">
                                <span className="text-[11px] px-2.5 py-1 rounded-lg bg-indigo-50 border border-indigo-200 text-indigo-800 font-semibold">
                                  👥 التنفيذ: كلنا الـ 7 معاً
                                </span>

                                {task.parallel_module_code && (
                                  <span className="text-[11px] px-2.5 py-1 rounded-lg bg-cyan-50 border border-cyan-200 text-cyan-900 font-medium">
                                    📚 بالتوازي مع Roadmap #{task.parallel_module_code}: {task.parallel_module_title_ar}
                                  </span>
                                )}
                              </div>
                            </div>

                            {/* Task Controls: Status + Slider */}
                            <div className="lg:w-64 bg-slate-50 rounded-xl p-3 border border-slate-200/80 space-y-2.5 shrink-0">
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-xs font-semibold text-slate-700">الحالة:</span>
                                <select
                                  value={task.status}
                                  disabled={busyKey === `prog-${task.id}`}
                                  onChange={(e) => updateProgress(task.id, { status: e.target.value })}
                                  className="text-xs px-2.5 py-1 rounded-lg border border-slate-300 bg-white font-medium"
                                >
                                  <option value="todo">لم يبدأ</option>
                                  <option value="in_progress">قيد التنفيذ</option>
                                  <option value="in_review">بانتظار المراجعة</option>
                                  <option value="done">مكتمل</option>
                                </select>
                              </div>

                              <div>
                                <div className="flex justify-between text-xs mb-1">
                                  <span className="text-slate-600">نسبة الإنجاز</span>
                                  <span className="font-bold text-indigo-700">{task.progress_pct}%</span>
                                </div>
                                <input
                                  type="range"
                                  min="0"
                                  max="100"
                                  step="5"
                                  value={task.progress_pct}
                                  onChange={(e) => updateProgress(task.id, { progress_pct: Number(e.target.value) })}
                                  className="w-full accent-indigo-600 cursor-pointer"
                                />
                              </div>
                            </div>
                          </div>

                          {/* GitHub / Deliverable Submissions Area */}
                          <div className="border-t border-slate-100 pt-3 space-y-2.5">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                                <Link2 className="w-4 h-4 text-indigo-600" />
                                روابط التسليم والـ GitHub ({task.submissions?.length || 0})
                              </span>
                              <div className="flex gap-2">
                                <button
                                  type="button"
                                  onClick={() =>
                                    setLinkForms((prev) => ({
                                      ...prev,
                                      [task.id]: prev[task.id]
                                        ? undefined
                                        : { link_url: '', link_type: 'github', note: '' },
                                    }))
                                  }
                                  className="text-xs px-3 py-1.5 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold"
                                >
                                  + رفع لينك GitHub / شغل
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setOpenComments((prev) => ({ ...prev, [task.id]: !prev[task.id] }))}
                                  className="text-xs px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center gap-1"
                                >
                                  <MessageSquare className="w-3.5 h-3.5" />
                                  مناقشة ({task.comments?.length || 0})
                                </button>
                              </div>
                            </div>

                            {linkForm && (
                              <div className="bg-indigo-50/60 border border-indigo-200 rounded-xl p-3 space-y-2">
                                <div className="grid grid-cols-1 md:grid-cols-12 gap-2">
                                  <select
                                    value={linkForm.link_type}
                                    onChange={(e) =>
                                      setLinkForms((prev) => ({
                                        ...prev,
                                        [task.id]: { ...linkForm, link_type: e.target.value },
                                      }))
                                    }
                                    className="md:col-span-3 px-2.5 py-2 rounded-lg border border-indigo-200 bg-white text-xs font-medium"
                                  >
                                    <option value="github">GitHub (Repo / PR / Commit)</option>
                                    <option value="colab">Google Colab / Kaggle</option>
                                    <option value="drive">Google Drive / Dataset</option>
                                    <option value="video">فيديو تجربة / Demo</option>
                                    <option value="docs">تقرير / Docs</option>
                                  </select>
                                  <input
                                    type="url"
                                    dir="ltr"
                                    value={linkForm.link_url}
                                    onChange={(e) =>
                                      setLinkForms((prev) => ({
                                        ...prev,
                                        [task.id]: { ...linkForm, link_url: e.target.value },
                                      }))
                                    }
                                    placeholder="https://github.com/osama409/..."
                                    className="md:col-span-9 px-3 py-2 rounded-lg border border-indigo-200 bg-white text-xs"
                                  />
                                </div>
                                <div className="flex flex-col sm:flex-row gap-2">
                                  <input
                                    type="text"
                                    value={linkForm.note}
                                    onChange={(e) =>
                                      setLinkForms((prev) => ({
                                        ...prev,
                                        [task.id]: { ...linkForm, note: e.target.value },
                                      }))
                                    }
                                    placeholder="ملخص الشغل المرفوع في اللينك ده..."
                                    className="flex-1 px-3 py-1.5 rounded-lg border border-indigo-200 bg-white text-xs"
                                  />
                                  <div className="flex gap-2 justify-end">
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setLinkForms((prev) => {
                                          const c = { ...prev };
                                          delete c[task.id];
                                          return c;
                                        })
                                      }
                                      className="px-3 py-1.5 rounded-lg text-xs text-slate-600 hover:bg-slate-200"
                                    >
                                      إلغاء
                                    </button>
                                    <button
                                      type="button"
                                      disabled={busyKey === `sub-${task.id}`}
                                      onClick={() => submitLink(task.id)}
                                      className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                                    >
                                      رفع اللينك
                                    </button>
                                  </div>
                                </div>
                              </div>
                            )}

                            {/* Submitted Links List */}
                            {task.submissions?.length > 0 && (
                              <div className="space-y-2">
                                {task.submissions.map((sub) => {
                                  const subMeta = SUB_STATUS_META[sub.review_status] || SUB_STATUS_META.pending;
                                  return (
                                    <div key={sub.id} className="bg-slate-50 rounded-xl p-3 border border-slate-200/80 space-y-2">
                                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                                        <div className="min-w-0">
                                          <div className="flex items-center gap-2 flex-wrap text-xs">
                                            <span className="font-bold text-slate-800">{sub.user_arabic_name}</span>
                                            <span className="px-2 py-0.5 rounded bg-slate-200 text-slate-700 text-[10px] font-mono uppercase">
                                              {sub.link_type}
                                            </span>
                                            <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${subMeta.cls}`}>
                                              {subMeta.label}
                                            </span>
                                            <span className="text-[10px] text-slate-400">{sub.created_at}</span>
                                          </div>
                                          <a
                                            href={sub.link_url}
                                            target="_blank"
                                            rel="noreferrer"
                                            className="text-xs text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1 mt-1 break-all"
                                          >
                                            {sub.link_url}
                                            <ExternalLink className="w-3 h-3 shrink-0" />
                                          </a>
                                          {sub.note && <div className="text-xs text-slate-600 mt-1">{sub.note}</div>}
                                          {sub.instructor_comment && (
                                            <div className="text-xs text-violet-900 bg-violet-50 border border-violet-200 rounded-lg px-2.5 py-1.5 mt-1.5 inline-flex items-center gap-1.5">
                                              <ShieldCheck className="w-3.5 h-3.5 text-violet-700 shrink-0" />
                                              <span><strong>توجيه م. أسماء:</strong> {sub.instructor_comment}</span>
                                            </div>
                                          )}
                                        </div>
                                      </div>

                                      {isInstructor && (
                                        <div className="flex flex-col sm:flex-row gap-2 pt-2 border-t border-slate-200/70">
                                          <input
                                            type="text"
                                            value={reviewComments[sub.id] ?? sub.instructor_comment ?? ''}
                                            onChange={(e) =>
                                              setReviewComments((prev) => ({ ...prev, [sub.id]: e.target.value }))
                                            }
                                            placeholder="تعليق البشمهندسة على التسليم..."
                                            className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs"
                                          />
                                          <div className="flex gap-1.5 shrink-0">
                                            <button
                                              type="button"
                                              disabled={busyKey === `rev-${sub.id}`}
                                              onClick={() => handleReviewSubmission(sub.id, 'approved')}
                                              className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                                            >
                                              اعتماد وإتمام ✓
                                            </button>
                                            <button
                                              type="button"
                                              disabled={busyKey === `rev-${sub.id}`}
                                              onClick={() => handleReviewSubmission(sub.id, 'needs_revision')}
                                              className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                                            >
                                              طلب تعديل
                                            </button>
                                          </div>
                                        </div>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            )}

                            {/* Task Comments */}
                            {showComments && (
                              <div className="border-t border-slate-100 pt-3 space-y-2">
                                {task.comments?.map((c) => (
                                  <div key={c.id} className="bg-slate-50 rounded-lg px-3 py-2 text-xs">
                                    <div className="flex items-center justify-between">
                                      <span className="font-bold text-slate-800">
                                        {c.author_arabic_name}
                                        {c.author_role === 'instructor' && (
                                          <span className="mr-1.5 text-[10px] px-1.5 py-0.5 rounded bg-violet-100 text-violet-800">
                                            المشرفة
                                          </span>
                                        )}
                                      </span>
                                      <span className="text-[10px] text-slate-400">{c.created_at}</span>
                                    </div>
                                    <p className="text-slate-700 mt-0.5">{c.body}</p>
                                  </div>
                                ))}
                                <div className="flex gap-2">
                                  <input
                                    type="text"
                                    value={commentDraft[task.id] || ''}
                                    onChange={(e) =>
                                      setCommentDraft((prev) => ({ ...prev, [task.id]: e.target.value }))
                                    }
                                    placeholder="أضف تعليقاً أو استفساراً على هذه الخطوة..."
                                    className="flex-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                                  />
                                  <button
                                    type="button"
                                    disabled={busyKey === `cmt-${task.id}`}
                                    onClick={() => postComment(task.id)}
                                    className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1"
                                  >
                                    <Send className="w-3.5 h-3.5" />
                                    إرسال
                                  </button>
                                </div>
                              </div>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
