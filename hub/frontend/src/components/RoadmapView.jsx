import React, { useState } from 'react';
import {
  BookOpen, CheckCircle2, Circle, Clock, ExternalLink, Link2,
  MessageSquare, Send, ShieldCheck, AlertCircle, ChevronDown, ChevronUp, User
} from 'lucide-react';
import { api } from '../api';

const STATUS_META = {
  not_started: { label: 'لم يبدأ', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  in_progress: { label: 'جاري التعلّم', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  completed: { label: 'مكتمل', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
};

const REVIEW_META = {
  none: { label: 'بدون تسليم', cls: 'bg-slate-100 text-slate-500' },
  pending: { label: 'بانتظار المراجعة', cls: 'bg-amber-100 text-amber-800' },
  approved: { label: 'معتمد من البشمهندسة ✓', cls: 'bg-emerald-100 text-emerald-800' },
  needs_revision: { label: 'يحتاج تعديل', cls: 'bg-rose-100 text-rose-800' },
};

export default function RoadmapView({
  currentUser,
  data,
  selectedMemberId,
  onSelectMember,
  onRefresh,
}) {
  const [expandedModules, setExpandedModules] = useState({});
  const [trackFilter, setTrackFilter] = useState('all');
  const [editingLink, setEditingLink] = useState({});
  const [openComments, setOpenComments] = useState({});
  const [commentText, setCommentText] = useState({});
  const [reviewDraft, setReviewDraft] = useState({});
  const [savingId, setSavingId] = useState(null);

  if (!data) {
    return <div className="p-8 text-center text-slate-500">جاري تحميل الـ Roadmap...</div>;
  }

  const { viewing_member, summary, modules, members } = data;
  const canEditProgress =
    currentUser.id === viewing_member.id || currentUser.role === 'lead' || currentUser.role === 'instructor';
  const isInstructor = currentUser.role === 'instructor';

  const filteredModules = modules.filter((m) => {
    if (trackFilter === 'all') return true;
    return m.track_type === trackFilter;
  });

  function isExpanded(modId, idx) {
    if (expandedModules[modId] !== undefined) return expandedModules[modId];
    return idx < 2; // Expand first 2 modules by default
  }

  function toggleModule(modId, idx) {
    setExpandedModules((prev) => ({ ...prev, [modId]: !isExpanded(modId, idx) }));
  }

  async function cycleTopicStatus(topic) {
    if (!canEditProgress) return;
    const order = ['not_started', 'in_progress', 'completed'];
    const nextStatus = order[(order.indexOf(topic.status) + 1) % order.length];
    setSavingId(`st-${topic.id}`);
    try {
      await api.updateTopicProgress(topic.id, {
        user_id: viewing_member.id,
        status: nextStatus,
      });
      await onRefresh();
    } finally {
      setSavingId(null);
    }
  }

  async function setTopicStatus(topic, nextStatus) {
    if (!canEditProgress) return;
    setSavingId(`st-${topic.id}`);
    try {
      await api.updateTopicProgress(topic.id, {
        user_id: viewing_member.id,
        status: nextStatus,
      });
      await onRefresh();
    } finally {
      setSavingId(null);
    }
  }

  async function saveTopicLink(topic) {
    const draft = editingLink[topic.id];
    if (!draft) return;
    setSavingId(`lk-${topic.id}`);
    try {
      await api.updateTopicProgress(topic.id, {
        user_id: viewing_member.id,
        submission_link: draft.link,
        submission_note: draft.note,
      });
      setEditingLink((prev) => {
        const copy = { ...prev };
        delete copy[topic.id];
        return copy;
      });
      await onRefresh();
    } finally {
      setSavingId(null);
    }
  }

  async function submitReview(topicId, reviewStatus) {
    const feedback = reviewDraft[topicId] ?? '';
    setSavingId(`rv-${topicId}`);
    try {
      await api.reviewTopic({
        user_id: viewing_member.id,
        topic_id: topicId,
        review_status: reviewStatus,
        instructor_feedback: feedback,
      });
      await onRefresh();
    } finally {
      setSavingId(null);
    }
  }

  async function sendTopicComment(topicId) {
    const txt = (commentText[topicId] || '').trim();
    if (!txt) return;
    setSavingId(`cm-${topicId}`);
    try {
      await api.createComment({
        target_type: 'topic',
        target_id: topicId,
        subject_user_id: viewing_member.id,
        body: txt,
      });
      setCommentText((prev) => ({ ...prev, [topicId]: '' }));
      await onRefresh();
    } finally {
      setSavingId(null);
    }
  }

  return (
    <div className="space-y-5">
      {/* Top Bar: Member Switcher + Summary */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-indigo-600" />
              خطة التعلّم (Roadmap Tracker + GitHub Links)
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              البشمهندسة Asmaa والتيم يقدروا يستعرضوا تقدم كل عضو بالظبط في كل نقطة، مع رفع لينك GitHub أو Notebook تحت كل موضوع.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-600 flex items-center gap-1">
              <User className="w-4 h-4 text-indigo-600" />
              عرض Roadmap العضو:
            </span>
            <select
              value={viewing_member.id}
              onChange={(e) => onSelectMember(Number(e.target.value))}
              className="px-3 py-2 rounded-xl border border-slate-300 bg-slate-50 text-sm font-semibold text-slate-800 focus:ring-2 focus:ring-indigo-500 outline-none"
            >
              {members.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.arabic_name} ({m.name}) {m.id === currentUser.id ? '— حسابك' : ''}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Viewing Member Stats Bar */}
        <div className="bg-slate-50 rounded-xl p-4 border border-slate-200/80 grid grid-cols-2 md:grid-cols-5 gap-3 items-center">
          <div className="col-span-2 md:col-span-2">
            <div className="flex items-center justify-between text-xs mb-1.5">
              <span className="font-bold text-slate-800">إنجاز {viewing_member.arabic_name} الكلي</span>
              <span className="font-bold text-indigo-700">
                {summary.completed_topics}/{summary.total_topics} ({summary.progress_pct}%)
              </span>
            </div>
            <div className="w-full h-2.5 bg-slate-200 rounded-full overflow-hidden">
              <div className="h-full bg-indigo-600 rounded-full transition-all" style={{ width: `${summary.progress_pct}%` }} />
            </div>
          </div>

          <div className="text-center p-2 bg-white rounded-lg border border-slate-200/70">
            <div className="text-[11px] text-slate-500">Core Roadmap (1–13)</div>
            <div className="text-sm font-bold text-indigo-700">{summary.core_progress_pct}%</div>
          </div>

          <div className="text-center p-2 bg-white rounded-lg border border-slate-200/70">
            <div className="text-[11px] text-slate-500">روابط مرفوعة</div>
            <div className="text-sm font-bold text-cyan-700">{summary.links_submitted}</div>
          </div>

          <div className="text-center p-2 bg-white rounded-lg border border-slate-200/70">
            <div className="text-[11px] text-slate-500">معتمد / مراجعة</div>
            <div className="text-sm font-bold text-emerald-700">
              {summary.approved_topics} <span className="text-amber-600 text-xs">/ {summary.pending_reviews} انتظار</span>
            </div>
          </div>
        </div>

        {/* Track Filter Pills */}
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'all', label: `كل الوحدات (${modules.length})` },
            { id: 'core_roadmap', label: 'Core CV Roadmap (اللي بعتها التيم)' },
            { id: 'systems_bridge', label: 'ORBIT Systems Bridge (Geo-ref / Pi 5 / MAVLink)' },
          ].map((f) => (
            <button
              key={f.id}
              onClick={() => setTrackFilter(f.id)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold transition ${
                trackFilter === f.id
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Modules Accordion */}
      <div className="space-y-4">
        {filteredModules.map((mod, idx) => {
          const expanded = isExpanded(mod.id, idx);
          return (
            <div key={mod.id} className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <button
                type="button"
                onClick={() => toggleModule(mod.id, idx)}
                className="w-full p-5 text-right hover:bg-slate-50/70 transition flex flex-col md:flex-row md:items-center justify-between gap-4"
              >
                <div className="space-y-1.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2.5 py-0.5 rounded-lg bg-slate-900 text-white font-mono text-xs font-bold">
                      #{mod.module_code}
                    </span>
                    <h3 className="font-bold text-base text-slate-900">{mod.title_ar}</h3>
                    <span className={`text-[11px] px-2.5 py-0.5 rounded-full font-semibold ${
                      mod.track_type === 'core_roadmap'
                        ? 'bg-indigo-100 text-indigo-800'
                        : 'bg-cyan-100 text-cyan-800'
                    }`}>
                      {mod.track_type === 'core_roadmap' ? 'Core Roadmap' : 'Systems Bridge'}
                    </span>
                    {mod.stage_number && (
                      <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                        مربوط بـ Stage {mod.stage_number}
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-slate-500">
                    <span className="ltr-inline font-medium">{mod.title}</span> • {mod.week_range}
                  </div>
                </div>

                <div className="flex items-center gap-4 shrink-0">
                  <div className="w-36">
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-500">{mod.completed_topics}/{mod.total_topics}</span>
                      <span className="font-bold text-indigo-700">{mod.progress_pct}%</span>
                    </div>
                    <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-600 rounded-full transition-all" style={{ width: `${mod.progress_pct}%` }} />
                    </div>
                  </div>
                  {expanded ? <ChevronUp className="w-5 h-5 text-slate-400" /> : <ChevronDown className="w-5 h-5 text-slate-400" />}
                </div>
              </button>

              {expanded && (
                <div className="border-t border-slate-200 p-5 bg-slate-50/40 space-y-4">
                  {/* Parallel Note + Resources */}
                  <div className="flex flex-col md:flex-row gap-3 justify-between bg-white p-3.5 rounded-xl border border-slate-200">
                    <div className="text-xs text-slate-700">
                      <strong className="text-indigo-700">التطبيق المتوازي في المشروع: </strong>
                      {mod.parallel_note_ar}
                    </div>
                    {mod.resources?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 shrink-0">
                        {mod.resources.map((r, rIdx) => (
                          <a
                            key={rIdx}
                            href={r.url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-medium"
                          >
                            {r.label}
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Subtopics Checklist (Spreadsheet Style) */}
                  <div className="space-y-2.5">
                    {mod.topics.map((topic) => {
                      const draft = editingLink[topic.id];
                      const showComments = openComments[topic.id];
                      const statusMeta = STATUS_META[topic.status] || STATUS_META.not_started;
                      const reviewMeta = REVIEW_META[topic.review_status] || REVIEW_META.none;

                      return (
                        <div key={topic.id} className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
                          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                            <div className="flex items-center gap-3">
                              <button
                                type="button"
                                disabled={!canEditProgress || savingId === `st-${topic.id}`}
                                onClick={() => cycleTopicStatus(topic)}
                                title="اضغط لتغيير الحالة"
                                className="shrink-0 disabled:opacity-60"
                              >
                                {topic.status === 'completed' ? (
                                  <CheckCircle2 className="w-6 h-6 text-emerald-600" />
                                ) : topic.status === 'in_progress' ? (
                                  <Clock className="w-6 h-6 text-amber-500" />
                                ) : (
                                  <Circle className="w-6 h-6 text-slate-300 hover:text-indigo-500" />
                                )}
                              </button>
                              <div>
                                <div className="font-semibold text-sm text-slate-900 ltr-inline text-right">
                                  {topic.title}
                                </div>
                                <div className="flex flex-wrap items-center gap-2 mt-1">
                                  <span className={`text-[11px] px-2 py-0.5 rounded-full border font-medium ${statusMeta.cls}`}>
                                    {statusMeta.label}
                                  </span>
                                  {topic.submission_link && (
                                    <span className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${reviewMeta.cls}`}>
                                      {reviewMeta.label}
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>

                            <div className="flex flex-wrap items-center gap-2">
                              {canEditProgress && (
                                <select
                                  value={topic.status}
                                  onChange={(e) => setTopicStatus(topic, e.target.value)}
                                  className="text-xs px-2.5 py-1.5 rounded-lg border border-slate-300 bg-slate-50"
                                >
                                  <option value="not_started">لم يبدأ</option>
                                  <option value="in_progress">جاري التعلّم</option>
                                  <option value="completed">مكتمل</option>
                                </select>
                              )}

                              {canEditProgress && (
                                <button
                                  type="button"
                                  onClick={() =>
                                    setEditingLink((prev) => ({
                                      ...prev,
                                      [topic.id]: prev[topic.id]
                                        ? undefined
                                        : { link: topic.submission_link || '', note: topic.submission_note || '' },
                                    }))
                                  }
                                  className="text-xs px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-indigo-50 text-slate-700 hover:text-indigo-700 font-semibold flex items-center gap-1"
                                >
                                  <Link2 className="w-3.5 h-3.5" />
                                  {topic.submission_link ? 'تعديل لينك GitHub' : 'رفع لينك GitHub / شغل'}
                                </button>
                              )}

                              <button
                                type="button"
                                onClick={() => setOpenComments((prev) => ({ ...prev, [topic.id]: !prev[topic.id] }))}
                                className="text-xs px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 flex items-center gap-1"
                              >
                                <MessageSquare className="w-3.5 h-3.5" />
                                <span>{topic.comments?.length || 0}</span>
                              </button>
                            </div>
                          </div>

                          {/* Submitted GitHub / Work Link Display */}
                          {topic.submission_link && !draft && (
                            <div className="bg-slate-50 rounded-lg px-3 py-2 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                              <div className="min-w-0">
                                <span className="font-semibold text-slate-700 ml-2">اللينك المرفوع:</span>
                                <a
                                  href={topic.submission_link}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1 break-all"
                                >
                                  {topic.submission_link}
                                  <ExternalLink className="w-3 h-3 shrink-0" />
                                </a>
                                {topic.submission_note && (
                                  <div className="text-slate-600 mt-1">ملاحظة: {topic.submission_note}</div>
                                )}
                              </div>
                            </div>
                          )}

                          {/* Edit / Add GitHub Link Form */}
                          {draft && (
                            <div className="bg-indigo-50/60 border border-indigo-200 rounded-xl p-3 space-y-2">
                              <div className="text-xs font-bold text-indigo-900">إضافة / تحديث لينك GitHub أو التطبيق العملي:</div>
                              <input
                                type="url"
                                dir="ltr"
                                value={draft.link}
                                onChange={(e) =>
                                  setEditingLink((prev) => ({
                                    ...prev,
                                    [topic.id]: { ...draft, link: e.target.value },
                                  }))
                                }
                                placeholder="https://github.com/username/repo/..."
                                className="w-full px-3 py-2 rounded-lg border border-indigo-200 bg-white text-xs"
                              />
                              <input
                                type="text"
                                value={draft.note}
                                onChange={(e) =>
                                  setEditingLink((prev) => ({
                                    ...prev,
                                    [topic.id]: { ...draft, note: e.target.value },
                                  }))
                                }
                                placeholder="وصف مختصر للي طبقته في اللينك ده..."
                                className="w-full px-3 py-2 rounded-lg border border-indigo-200 bg-white text-xs"
                              />
                              <div className="flex gap-2 justify-end">
                                <button
                                  type="button"
                                  onClick={() =>
                                    setEditingLink((prev) => {
                                      const c = { ...prev };
                                      delete c[topic.id];
                                      return c;
                                    })
                                  }
                                  className="px-3 py-1.5 rounded-lg text-xs text-slate-600 hover:bg-slate-200"
                                >
                                  إلغاء
                                </button>
                                <button
                                  type="button"
                                  disabled={savingId === `lk-${topic.id}`}
                                  onClick={() => saveTopicLink(topic)}
                                  className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                                >
                                  حفظ اللينك
                                </button>
                              </div>
                            </div>
                          )}

                          {/* Instructor Feedback / Review Panel */}
                          {(topic.instructor_feedback || (isInstructor && topic.submission_link)) && (
                            <div className="bg-violet-50/70 border border-violet-200 rounded-xl p-3 space-y-2">
                              {topic.instructor_feedback && (
                                <div className="text-xs text-violet-950">
                                  <strong className="inline-flex items-center gap-1 text-violet-800">
                                    <ShieldCheck className="w-3.5 h-3.5" />
                                    ملاحظة م. أسماء إبراهيم:
                                  </strong>{' '}
                                  {topic.instructor_feedback}
                                </div>
                              )}
                              {isInstructor && (
                                <div className="flex flex-col sm:flex-row gap-2 items-stretch sm:items-center">
                                  <input
                                    type="text"
                                    value={reviewDraft[topic.id] ?? topic.instructor_feedback ?? ''}
                                    onChange={(e) =>
                                      setReviewDraft((prev) => ({ ...prev, [topic.id]: e.target.value }))
                                    }
                                    placeholder="اكتبي توجيه أو تقييم للعضو هنا..."
                                    className="flex-1 px-3 py-1.5 rounded-lg border border-violet-200 bg-white text-xs"
                                  />
                                  <div className="flex gap-1.5 shrink-0">
                                    <button
                                      type="button"
                                      disabled={savingId === `rv-${topic.id}`}
                                      onClick={() => submitReview(topic.id, 'approved')}
                                      className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                                    >
                                      اعتماد ✓
                                    </button>
                                    <button
                                      type="button"
                                      disabled={savingId === `rv-${topic.id}`}
                                      onClick={() => submitReview(topic.id, 'needs_revision')}
                                      className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                                    >
                                      طلب تعديل
                                    </button>
                                  </div>
                                </div>
                              )}
                            </div>
                          )}

                          {/* Comments Thread */}
                          {showComments && (
                            <div className="border-t border-slate-100 pt-3 space-y-2">
                              {topic.comments?.length === 0 ? (
                                <div className="text-xs text-slate-400">لا توجد تعليقات على هذه النقطة بعد.</div>
                              ) : (
                                topic.comments.map((c) => (
                                  <div key={c.id} className="bg-slate-50 rounded-lg px-3 py-2 text-xs">
                                    <div className="flex items-center justify-between mb-0.5">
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
                                    <p className="text-slate-700">{c.body}</p>
                                  </div>
                                ))
                              )}

                              <div className="flex gap-2">
                                <input
                                  type="text"
                                  value={commentText[topic.id] || ''}
                                  onChange={(e) => setCommentText((prev) => ({ ...prev, [topic.id]: e.target.value }))}
                                  placeholder="اكتب سؤالاً أو تعليقاً على هذه النقطة..."
                                  className="flex-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs"
                                />
                                <button
                                  type="button"
                                  disabled={savingId === `cm-${topic.id}`}
                                  onClick={() => sendTopicComment(topic.id)}
                                  className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold flex items-center gap-1"
                                >
                                  <Send className="w-3.5 h-3.5" />
                                  إرسال
                                </button>
                              </div>
                            </div>
                          )}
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
