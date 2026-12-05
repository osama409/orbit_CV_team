import React, { useState } from 'react';
import {
  CheckCircle2, Clock, FolderGit2, MessageSquare, Megaphone,
  Layers, Users, ExternalLink, Plus, ArrowLeft, BookOpen
} from 'lucide-react';
import { api } from '../api';

export default function DashboardView({
  user,
  data,
  onNavigate,
  onInspectMember,
  onOpenChat,
  onViewMemberRoadmap,
  onRefresh,
}) {
  const [showAnnounceForm, setShowAnnounceForm] = useState(false);
  const [annTitle, setAnnTitle] = useState('');
  const [annBody, setAnnBody] = useState('');
  const [annPriority, setAnnPriority] = useState('normal');
  const [savingAnn, setSavingAnn] = useState(false);

  if (!data) {
    return <div className="p-8 text-center text-slate-500">جاري تحميل لوحة التحكم...</div>;
  }

  const { project, team_roadmap_avg_pct, members, pending_task_submissions, pending_topic_submissions, announcements, team_structure_mode } = data;
  const totalPending = (pending_task_submissions?.length || 0) + (pending_topic_submissions?.length || 0);
  const totalLinksSubmitted = members.reduce((acc, m) => acc + (m.roadmap?.links_submitted || 0) + (m.task_submissions_count || 0), 0);

  async function submitAnnouncement(e) {
    e.preventDefault();
    if (!annTitle.trim() || !annBody.trim()) return;
    setSavingAnn(true);
    try {
      await api.createAnnouncement({ title: annTitle, body: annBody, priority: annPriority });
      setAnnTitle('');
      setAnnBody('');
      setShowAnnounceForm(false);
      onRefresh();
    } finally {
      setSavingAnn(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-gradient-to-l from-indigo-700 via-indigo-800 to-slate-900 rounded-2xl p-6 text-white shadow-lg flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-xs bg-white/10 px-3 py-1 rounded-full mb-2">
            <span>خطة الـ 3 شهور (12 أسبوع)</span>
            <span>•</span>
            <span>نظام العمل الحالي: {team_structure_mode === 'squad' ? 'الفريقين (Two Squads)' : 'التخصص الفردي (7 Roles)'}</span>
          </div>
          <h2 className="text-2xl font-bold">
            أهلاً بك، {user.arabic_name}
          </h2>
          <p className="text-indigo-100 text-sm mt-1">
            {user.role === 'instructor'
              ? 'لوحة إشراف البشمهندسة Asmaa Ibrahim — متابعة تقدم كل عضو في الـ Roadmap، مراجعة روابط GitHub، والتواصل المباشر.'
              : 'متابعة رحلة التعلّم بالتوازي مع مراحل مشروع ORBIT CV ورفع روابط GitHub للمراجعة.'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => onNavigate('parallel')}
            className="px-4 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-white text-sm font-medium transition flex items-center gap-2"
          >
            <Layers className="w-4 h-4" />
            خريطة التوازي
          </button>
          <button
            onClick={() => onNavigate('project')}
            className="px-4 py-2 rounded-xl bg-cyan-400 hover:bg-cyan-300 text-slate-950 text-sm font-bold transition flex items-center gap-2"
          >
            مراحل المشروع
            <ArrowLeft className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>تقدم المشروع الكلي</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{project.overall_progress_pct}%</div>
          <div className="w-full h-2 bg-slate-100 rounded-full mt-2 overflow-hidden">
            <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${project.overall_progress_pct}%` }} />
          </div>
          <div className="text-xs text-slate-500 mt-1.5">{project.done_tasks} من {project.total_tasks} تاسك مكتملة</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>متوسط الـ Roadmap للتيم</span>
            <BookOpen className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{team_roadmap_avg_pct}%</div>
          <div className="w-full h-2 bg-slate-100 rounded-full mt-2 overflow-hidden">
            <div className="h-full bg-indigo-500 rounded-full transition-all" style={{ width: `${team_roadmap_avg_pct}%` }} />
          </div>
          <div className="text-xs text-slate-500 mt-1.5">متوسط إنجاز الـ 7 أعضاء</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>روابط GitHub والشغل المرفوعة</span>
            <FolderGit2 className="w-4 h-4 text-cyan-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{totalLinksSubmitted}</div>
          <div className="text-xs text-slate-500 mt-3">تشمل روابط الرود ماب ومراحل المشروع</div>
        </div>

        <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between text-slate-500 text-xs mb-2">
            <span>بانتظار مراجعة البشمهندسة</span>
            <Clock className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900">{totalPending}</div>
          <div className="text-xs text-slate-500 mt-3">
            {pending_task_submissions.length} تسليم مشروع • {pending_topic_submissions.length} نقطة رود ماب
          </div>
        </div>
      </div>

      {/* Instructor Review Queue (visible when pending items exist) */}
      {totalPending > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-2xl p-5">
          <h3 className="font-bold text-amber-950 text-sm mb-3 flex items-center gap-2">
            <Clock className="w-4 h-4 text-amber-600" />
            تسليمات بانتظار المراجعة ({totalPending})
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {pending_task_submissions.slice(0, 4).map((s) => (
              <div key={`ts-${s.id}`} className="bg-white rounded-xl p-3 border border-amber-200/80 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-xs font-bold text-slate-800 truncate">
                    [{s.task_code}] {s.task_title_ar}
                  </div>
                  <div className="text-xs text-slate-500">بواسطة: {s.user_arabic_name}</div>
                  <a href={s.link_url} target="_blank" rel="noreferrer" className="text-xs text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1 mt-1">
                    {s.link_url.slice(0, 42)}...
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
                <button
                  onClick={() => onNavigate('project')}
                  className="px-3 py-1.5 rounded-lg bg-amber-100 hover:bg-amber-200 text-amber-900 text-xs font-semibold shrink-0"
                >
                  مراجعة
                </button>
              </div>
            ))}
            {pending_topic_submissions.slice(0, 4).map((t) => (
              <div key={`tp-${t.id}`} className="bg-white rounded-xl p-3 border border-amber-200/80 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-xs font-bold text-slate-800 truncate">{t.topic_title}</div>
                  <div className="text-xs text-slate-500">{t.user_arabic_name} • {t.module_title_ar}</div>
                  <a href={t.submission_link} target="_blank" rel="noreferrer" className="text-xs text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1 mt-1">
                    {t.submission_link.slice(0, 42)}...
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
                <button
                  onClick={() => onViewMemberRoadmap(t.user_id)}
                  className="px-3 py-1.5 rounded-lg bg-indigo-100 hover:bg-indigo-200 text-indigo-900 text-xs font-semibold shrink-0"
                >
                  فحص
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 7 Members Progress Grid */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
            <Users className="w-5 h-5 text-indigo-600" />
            متابعة أعضاء الفريق (7 مهندسين)
          </h3>
          <span className="text-xs text-slate-500">عرض فوري لتقدم كل فرد في الـ Roadmap والمشروع</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {members.map((m) => (
            <div key={m.id} className="bg-white rounded-2xl p-5 border border-slate-200 shadow-sm hover:border-indigo-300 transition flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div className="flex items-center gap-3">
                    <div
                      className="w-11 h-11 rounded-xl flex items-center justify-center text-white font-bold text-sm shrink-0"
                      style={{ backgroundColor: m.avatar_color }}
                    >
                      {m.name.slice(0, 2).toUpperCase()}
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h4 className="font-bold text-slate-900">{m.arabic_name}</h4>
                        <span className="text-xs text-slate-400 font-mono">({m.name})</span>
                      </div>
                      <div className="text-[11px] text-indigo-700 font-medium mt-0.5">{m.squad_name}</div>
                      <div className="text-[11px] text-slate-500">{m.individual_role_ar}</div>
                    </div>
                  </div>
                </div>

                {/* Progress Bars */}
                <div className="space-y-2.5 mt-4">
                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-600 font-medium">تقدم الـ Roadmap</span>
                      <span className="font-bold text-indigo-700">
                        {m.roadmap.completed_topics}/{m.roadmap.total_topics} ({m.roadmap.progress_pct}%)
                      </span>
                    </div>
                    <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-indigo-600 rounded-full transition-all" style={{ width: `${m.roadmap.progress_pct}%` }} />
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-xs mb-1">
                      <span className="text-slate-600 font-medium">مهام المشروع المسندة</span>
                      <span className="font-bold text-emerald-700">
                        {m.owned_tasks_done}/{m.owned_tasks_count} ({m.owned_tasks_progress_pct}%)
                      </span>
                    </div>
                    <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-emerald-500 rounded-full transition-all" style={{ width: `${m.owned_tasks_progress_pct}%` }} />
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-3 text-xs text-slate-500 mt-3 pt-3 border-t border-slate-100">
                  <span>روابط مرفوعة: <strong className="text-slate-800">{m.roadmap.links_submitted + m.task_submissions_count}</strong></span>
                  <span>•</span>
                  <span>معتمد: <strong className="text-emerald-700">{m.roadmap.approved_topics}</strong></span>
                  {m.roadmap.pending_reviews > 0 && (
                    <>
                      <span>•</span>
                      <span className="text-amber-600 font-semibold">{m.roadmap.pending_reviews} للمراجعة</span>
                    </>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 mt-4">
                <button
                  onClick={() => onViewMemberRoadmap(m.id)}
                  className="px-2.5 py-2 rounded-xl bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold transition"
                >
                  الرود ماب
                </button>
                <button
                  onClick={() => onInspectMember(m.id)}
                  className="px-2.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold transition"
                >
                  ملف الإنجاز
                </button>
                <button
                  onClick={() => onOpenChat(m.id)}
                  className="px-2.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-700 text-xs font-semibold transition flex items-center justify-center gap-1 relative"
                >
                  <MessageSquare className="w-3.5 h-3.5" />
                  تواصل
                  {m.unread_from_member > 0 && (
                    <span className="absolute -top-1 -left-1 w-4 h-4 rounded-full bg-rose-500 text-white text-[10px] flex items-center justify-center">
                      {m.unread_from_member}
                    </span>
                  )}
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Bottom Row: 6 Stages Summary + Announcements */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-slate-900">تقدم المراحل الست للمشروع (3 شهور)</h3>
            <button onClick={() => onNavigate('project')} className="text-xs text-indigo-600 hover:underline font-semibold">
              فتح التفاصيل ←
            </button>
          </div>
          <div className="space-y-3">
            {project.stages.map((s) => (
              <div key={s.id} className="p-3 rounded-xl bg-slate-50 border border-slate-200/70">
                <div className="flex items-center justify-between text-xs mb-1.5">
                  <span className="font-bold text-slate-800">{s.title_ar}</span>
                  <span className="text-slate-500">{s.month_label} | {s.week_range}</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="flex-1 h-2 bg-slate-200 rounded-full overflow-hidden">
                    <div className="h-full bg-cyan-600 rounded-full transition-all" style={{ width: `${s.progress_pct}%` }} />
                  </div>
                  <span className="text-xs font-bold text-slate-700 w-12 text-left">{s.progress_pct}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 bg-white rounded-2xl p-5 border border-slate-200 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-bold text-slate-900 flex items-center gap-2">
              <Megaphone className="w-4 h-4 text-rose-500" />
              تنبيهات وإعلانات الفريق
            </h3>
            {(user.role === 'instructor' || user.role === 'lead') && (
              <button
                onClick={() => setShowAnnounceForm(!showAnnounceForm)}
                className="text-xs px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 font-semibold flex items-center gap-1"
              >
                <Plus className="w-3.5 h-3.5" />
                إعلان جديد
              </button>
            )}
          </div>

          {showAnnounceForm && (
            <form onSubmit={submitAnnouncement} className="mb-4 p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <input
                type="text"
                required
                value={annTitle}
                onChange={(e) => setAnnTitle(e.target.value)}
                placeholder="عنوان التنبيه..."
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <textarea
                required
                rows={2}
                value={annBody}
                onChange={(e) => setAnnBody(e.target.value)}
                placeholder="التفاصيل..."
                className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
              />
              <div className="flex items-center justify-between">
                <select
                  value={annPriority}
                  onChange={(e) => setAnnPriority(e.target.value)}
                  className="text-xs border border-slate-300 rounded-lg px-2 py-1"
                >
                  <option value="normal">عادي</option>
                  <option value="important">هام جداً</option>
                </select>
                <button
                  type="submit"
                  disabled={savingAnn}
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold"
                >
                  نشر
                </button>
              </div>
            </form>
          )}

          <div className="space-y-3">
            {announcements.map((a) => (
              <div
                key={a.id}
                className={`p-3.5 rounded-xl border ${
                  a.priority === 'important' ? 'bg-rose-50/70 border-rose-200' : 'bg-slate-50 border-slate-200'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="font-bold text-xs text-slate-900">{a.title}</span>
                  {a.priority === 'important' && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-bold">هام</span>
                  )}
                </div>
                <p className="text-xs text-slate-700 leading-relaxed">{a.body}</p>
                <div className="text-[10px] text-slate-400 mt-2">
                  {a.author_arabic_name} • {a.created_at}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
