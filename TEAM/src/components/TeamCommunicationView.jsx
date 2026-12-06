import React, { useEffect, useRef, useState } from 'react';
import {
  MessageSquare, Send, UserCheck, BookOpen, ExternalLink,
  Layers, CheckCircle2, Clock, AlertCircle
} from 'lucide-react';
import { api } from '../api';

export default function TeamCommunicationView({
  currentUser,
  initialPeerId,
  initialSubTab = 'chat',
  onViewMemberRoadmap,
  onUnreadUpdated,
}) {
  const [threads, setThreads] = useState([]);
  const [selectedPeerId, setSelectedPeerId] = useState(initialPeerId || null);
  const [subTab, setSubTab] = useState(initialSubTab); // 'chat' | 'profile'
  const [messages, setMessages] = useState([]);
  const [peerDetail, setPeerDetail] = useState(null);
  const [msgText, setMsgText] = useState('');
  const [sending, setSending] = useState(false);
  const chatEndRef = useRef(null);

  async function loadThreads() {
    const res = await api.messageThreads();
    const list = res.threads || [];
    setThreads(list);
    if (!selectedPeerId && list.length > 0) {
      setSelectedPeerId(list[0].peer.id);
    }
  }

  async function loadSelectedPeer(peerId) {
    if (!peerId) return;
    const conv = await api.conversation(peerId);
    setMessages(conv.messages || []);
    if (conv.peer.role !== 'instructor') {
      const det = await api.memberDetail(peerId);
      setPeerDetail(det);
    } else {
      setPeerDetail(null);
      if (subTab === 'profile') setSubTab('chat');
    }
    if (onUnreadUpdated) onUnreadUpdated();
  }

  useEffect(() => {
    loadThreads();
  }, []);

  useEffect(() => {
    if (initialPeerId) {
      setSelectedPeerId(initialPeerId);
    }
  }, [initialPeerId]);

  useEffect(() => {
    if (initialSubTab) setSubTab(initialSubTab);
  }, [initialSubTab]);

  useEffect(() => {
    if (selectedPeerId) {
      loadSelectedPeer(selectedPeerId);
      loadThreads();
    }
  }, [selectedPeerId]);

  // Light polling every 5 seconds while chat is open for fresh messages
  useEffect(() => {
    if (!selectedPeerId) return;
    const timer = setInterval(() => {
      api.conversation(selectedPeerId).then((conv) => {
        setMessages(conv.messages || []);
      }).catch(() => {});
    }, 5000);
    return () => clearInterval(timer);
  }, [selectedPeerId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages.length]);

  async function handleSend(e) {
    e.preventDefault();
    if (!msgText.trim() || !selectedPeerId) return;
    setSending(true);
    try {
      await api.sendMessage(selectedPeerId, msgText.trim());
      setMsgText('');
      await loadSelectedPeer(selectedPeerId);
      await loadThreads();
    } finally {
      setSending(false);
    }
  }

  const activeThread = threads.find((t) => t.peer.id === selectedPeerId);
  const activePeer = activeThread?.peer;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 min-h-[620px]">
      {/* Sidebar: Team & Instructor Peers */}
      <div className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
        <div className="p-4 border-b border-slate-200 bg-slate-50">
          <h2 className="font-bold text-slate-900 text-sm flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-indigo-600" />
            أعضاء الفريق والإشراف
          </h2>
          <p className="text-[11px] text-slate-500 mt-0.5">
            اختر أي عضو لمتابعة تفاصيل إنجازه في الرود ماب أو مراسلته مباشرة
          </p>
        </div>

        <div className="divide-y divide-slate-100 overflow-y-auto flex-1">
          {threads.map((t) => {
            const p = t.peer;
            const isSelected = p.id === selectedPeerId;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => setSelectedPeerId(p.id)}
                className={`w-full p-3.5 text-right hover:bg-slate-50 transition flex items-start gap-3 ${
                  isSelected ? 'bg-indigo-50/80 border-r-4 border-indigo-600' : ''
                }`}
              >
                <div
                  className="w-10 h-10 rounded-xl flex items-center justify-center text-white text-xs font-bold shrink-0"
                  style={{ backgroundColor: p.avatar_color }}
                >
                  {p.name.slice(0, 2).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-sm text-slate-900 truncate">{p.arabic_name}</span>
                    {t.unread_count > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                        {t.unread_count}
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-slate-500 truncate">
                    {p.role === 'instructor' ? 'المعيدة المشرفة' : p.squad_name}
                  </div>
                  {t.last_message && (
                    <div className="text-[11px] text-slate-400 truncate mt-1">
                      {t.last_message.body}
                    </div>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Right Panel: Profile Inspector OR Direct Chat */}
      <div className="lg:col-span-8 bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
        {activePeer ? (
          <>
            {/* Peer Header + SubTabs */}
            <div className="p-4 border-b border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div
                  className="w-11 h-11 rounded-xl flex items-center justify-center text-white font-bold text-sm shrink-0"
                  style={{ backgroundColor: activePeer.avatar_color }}
                >
                  {activePeer.name.slice(0, 2).toUpperCase()}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="font-bold text-slate-900">{activePeer.arabic_name}</h3>
                    <span className="text-xs text-slate-400 font-mono ltr-inline">{activePeer.email}</span>
                  </div>
                  <div className="text-xs text-slate-600">{activePeer.individual_role_ar}</div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setSubTab('chat')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 ${
                    subTab === 'chat' ? 'bg-indigo-600 text-white' : 'bg-white border border-slate-200 text-slate-700'
                  }`}
                >
                  <MessageSquare className="w-3.5 h-3.5" />
                  محادثة مباشرة
                </button>
                {activePeer.role !== 'instructor' && (
                  <button
                    type="button"
                    onClick={() => setSubTab('profile')}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold transition flex items-center gap-1.5 ${
                      subTab === 'profile' ? 'bg-emerald-600 text-white' : 'bg-white border border-slate-200 text-slate-700'
                    }`}
                  >
                    <UserCheck className="w-3.5 h-3.5" />
                    تقرير التقدم التفصيلي
                  </button>
                )}
              </div>
            </div>

            {/* SubTab 1: 1-on-1 Direct Chat */}
            {subTab === 'chat' && (
              <div className="flex-1 flex flex-col min-h-[460px]">
                <div className="flex-1 p-4 space-y-3 overflow-y-auto max-h-[440px] bg-slate-50/40">
                  {messages.length === 0 ? (
                    <div className="text-center text-slate-400 text-sm py-12">
                      ابدأ محادثة مباشرة مع {activePeer.arabic_name}...
                    </div>
                  ) : (
                    messages.map((m) => {
                      const isMe = m.sender_id === currentUser.id;
                      return (
                        <div key={m.id} className={`flex ${isMe ? 'justify-start' : 'justify-end'}`}>
                          <div
                            className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm shadow-sm ${
                              isMe
                                ? 'bg-indigo-600 text-white rounded-tr-sm'
                                : 'bg-white border border-slate-200 text-slate-800 rounded-tl-sm'
                            }`}
                          >
                            <div className={`text-[10px] mb-1 ${isMe ? 'text-indigo-200' : 'text-slate-400'}`}>
                              {m.sender_arabic_name} • {m.created_at}
                            </div>
                            <div className="leading-relaxed whitespace-pre-wrap">{m.body}</div>
                          </div>
                        </div>
                      );
                    })
                  )}
                  <div ref={chatEndRef} />
                </div>

                <form onSubmit={handleSend} className="p-3 border-t border-slate-200 bg-white flex gap-2">
                  <input
                    type="text"
                    value={msgText}
                    onChange={(e) => setMsgText(e.target.value)}
                    placeholder={`اكتب رسالة مباشرة لـ ${activePeer.arabic_name}...`}
                    className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-indigo-500 outline-none"
                  />
                  <button
                    type="submit"
                    disabled={sending || !msgText.trim()}
                    className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-sm font-semibold flex items-center gap-2"
                  >
                    <Send className="w-4 h-4" />
                    إرسال
                  </button>
                </form>
              </div>
            )}

            {/* SubTab 2: Detailed Progress Inspector */}
            {subTab === 'profile' && peerDetail && (
              <div className="p-5 space-y-5 overflow-y-auto max-h-[520px]">
                {/* Summary Strip */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="p-3 rounded-xl bg-indigo-50 border border-indigo-200">
                    <div className="text-[11px] text-indigo-700">تقدم الرود ماب</div>
                    <div className="text-lg font-bold text-indigo-950">{peerDetail.roadmap_summary.progress_pct}%</div>
                  </div>
                  <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200">
                    <div className="text-[11px] text-emerald-700">موضوعات مكتملة</div>
                    <div className="text-lg font-bold text-emerald-950">
                      {peerDetail.roadmap_summary.completed_topics}/{peerDetail.roadmap_summary.total_topics}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-cyan-50 border border-cyan-200">
                    <div className="text-[11px] text-cyan-700">روابط مرفوعة</div>
                    <div className="text-lg font-bold text-cyan-950">
                      {peerDetail.roadmap_summary.links_submitted + peerDetail.task_submissions.length}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-200">
                    <div className="text-[11px] text-amber-700">بانتظار الاعتماد</div>
                    <div className="text-lg font-bold text-amber-950">{peerDetail.roadmap_summary.pending_reviews}</div>
                  </div>
                </div>

                {/* Module-by-module progress */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <h4 className="font-bold text-sm text-slate-900 flex items-center gap-1.5">
                      <BookOpen className="w-4 h-4 text-indigo-600" />
                      تفصيل إنجاز الـ Roadmap وحدة بوحدة
                    </h4>
                    <button
                      type="button"
                      onClick={() => onViewMemberRoadmap(activePeer.id)}
                      className="text-xs text-indigo-600 hover:underline font-semibold"
                    >
                      فتح الرود ماب الكاملة للعضو ←
                    </button>
                  </div>
                  <div className="space-y-2">
                    {peerDetail.module_breakdown.map((m) => (
                      <div key={m.id} className="p-2.5 rounded-xl border border-slate-200 bg-slate-50/70">
                        <div className="flex items-center justify-between text-xs mb-1">
                          <span className="font-semibold text-slate-800">
                            #{m.module_code} — {m.title_ar}
                          </span>
                          <span className="font-bold text-indigo-700">
                            {m.completed_topics}/{m.total_topics} ({m.progress_pct}%)
                          </span>
                        </div>
                        <div className="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden">
                          <div className="h-full bg-indigo-600 rounded-full" style={{ width: `${m.progress_pct}%` }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Submitted Links */}
                <div>
                  <h4 className="font-bold text-sm text-slate-900 mb-2">
                    كل روابط الـ GitHub والتسليمات المرفوعة ({peerDetail.topic_submissions.length + peerDetail.task_submissions.length})
                  </h4>
                  {peerDetail.topic_submissions.length + peerDetail.task_submissions.length === 0 ? (
                    <div className="text-xs text-slate-400 p-3 bg-slate-50 rounded-xl border border-slate-200">
                      لم يرفع هذا العضو أي روابط شغل حتى الآن.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {peerDetail.task_submissions.map((s) => (
                        <div key={`ts-${s.id}`} className="p-2.5 rounded-xl border border-slate-200 text-xs flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <span className="font-bold text-emerald-700">[{s.task_code}]</span> {s.task_title_ar}
                            <div>
                              <a href={s.link_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1">
                                {s.link_url} <ExternalLink className="w-3 h-3" />
                              </a>
                            </div>
                          </div>
                          <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] shrink-0">
                            {s.review_status}
                          </span>
                        </div>
                      ))}
                      {peerDetail.topic_submissions.map((t) => (
                        <div key={`tp-${t.id}`} className="p-2.5 rounded-xl border border-slate-200 text-xs flex items-center justify-between gap-2">
                          <div className="min-w-0">
                            <span className="font-bold text-indigo-700">[#{t.module_code}]</span> {t.topic_title}
                            <div>
                              <a href={t.submission_link} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline ltr-inline inline-flex items-center gap-1">
                                {t.submission_link} <ExternalLink className="w-3 h-3" />
                              </a>
                            </div>
                          </div>
                          <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] shrink-0">
                            {t.review_status}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Assigned Project Tasks */}
                <div>
                  <h4 className="font-bold text-sm text-slate-900 mb-2 flex items-center gap-1.5">
                    <Layers className="w-4 h-4 text-emerald-600" />
                    مهام المشروع المسندة ({peerDetail.assigned_tasks.length})
                  </h4>
                  <div className="space-y-2">
                    {peerDetail.assigned_tasks.map((t) => (
                      <div key={t.id} className="p-2.5 rounded-xl border border-slate-200 text-xs flex items-center justify-between">
                        <div>
                          <span className="font-mono font-bold text-slate-700 ml-1.5">{t.code}</span>
                          {t.title_ar}
                          <div className="text-[10px] text-slate-500">Stage {t.stage_number}</div>
                        </div>
                        <span className="font-bold text-emerald-700">{t.progress_pct}%</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-slate-400 text-sm">
            اختر عضواً من القائمة الجانبية
          </div>
        )}
      </div>
    </div>
  );
}
