import React, { useCallback, useEffect, useState } from 'react';
import {
  LayoutDashboard, ArrowLeftRight, BookOpen, Layers, MessageSquare,
  LogOut, Rocket, RefreshCw, Menu, X, Download, Cloud, CloudOff, CheckCircle2, AlertCircle
} from 'lucide-react';
import { api, getStoredToken, setStoredToken } from './api';
import LoginView from './components/LoginView';
import DashboardView from './components/DashboardView';
import ParallelMatrixView from './components/ParallelMatrixView';
import RoadmapView from './components/RoadmapView';
import ProjectView from './components/ProjectView';
import TeamCommunicationView from './components/TeamCommunicationView';

export default function App() {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [tab, setTab] = useState('dashboard');
  const [unreadCount, setUnreadCount] = useState(0);
  const [activeMode, setActiveMode] = useState('unified');
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [installPrompt, setInstallPrompt] = useState(null);

  // Firebase Cloud Sync state
  const [fbStatus, setFbStatus] = useState({ configured: false, database_url: '', auto_sync: true, last_sync_at: '', last_error: '' });
  const [showFbModal, setShowFbModal] = useState(false);
  const [fbUrlInput, setFbUrlInput] = useState('');
  const [fbAutoSync, setFbAutoSync] = useState(true);
  const [fbBusy, setFbBusy] = useState(false);
  const [fbFeedback, setFbFeedback] = useState({ type: '', text: '' });

  useEffect(() => {
    const handler = (e) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener('beforeinstallprompt', handler);
    return () => window.removeEventListener('beforeinstallprompt', handler);
  }, []);

  // Page data caches
  const [dashboardData, setDashboardData] = useState(null);
  const [parallelData, setParallelData] = useState(null);
  const [roadmapData, setRoadmapData] = useState(null);
  const [roadmapMemberId, setRoadmapMemberId] = useState(null);
  const [projectData, setProjectData] = useState(null);
  const [chatPeerId, setChatPeerId] = useState(null);
  const [commSubTab, setCommSubTab] = useState('chat');

  const refreshMe = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setBooting(false);
      return;
    }
    try {
      const res = await api.me();
      setUser(res.user);
      setUnreadCount(res.unread_messages || 0);
      setActiveMode(res.team_structure_mode || 'squad');
    } catch {
      setUser(null);
      setStoredToken('');
    } finally {
      setBooting(false);
    }
  }, []);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const loadTabData = useCallback(async (currentTab, rmMemberId = roadmapMemberId, modeOverride = activeMode) => {
    if (!user) return;
    try {
      if (currentTab === 'dashboard') {
        setDashboardData(await api.dashboard());
      } else if (currentTab === 'parallel') {
        setParallelData(await api.parallelMatrix());
      } else if (currentTab === 'roadmap') {
        setRoadmapData(await api.roadmap(rmMemberId));
      } else if (currentTab === 'project') {
        setProjectData(await api.project(modeOverride));
      }
      const meRes = await api.me();
      setUnreadCount(meRes.unread_messages || 0);
    } catch (err) {
      console.error(err);
    }
  }, [user, roadmapMemberId, activeMode]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (user) {
      loadTabData(tab);
    }
  }, [user, tab, roadmapMemberId, activeMode, loadTabData]);

  const refreshFirebaseStatus = useCallback(async () => {
    if (!user) return;
    try {
      const st = await api.firebaseStatus();
      setFbStatus(st);
      setFbUrlInput((prev) => prev || st.database_url || '');
      setFbAutoSync(st.auto_sync ?? true);
    } catch {
      // ignore
    }
  }, [user]);

  useEffect(() => {
    if (user) {
      refreshFirebaseStatus();
    }
  }, [user, refreshFirebaseStatus]);

  // Periodic background cloud sync every 15s when Firebase URL is configured
  useEffect(() => {
    if (!user || !fbStatus.configured || !fbStatus.auto_sync) return;
    const timer = setInterval(async () => {
      try {
        const res = await api.firebaseSyncNow();
        setFbStatus((prev) => ({ ...prev, last_sync_at: res.last_sync_at || prev.last_sync_at, last_error: '' }));
        loadTabData(tab);
      } catch {
        // silent retry on next tick
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [user, fbStatus.configured, fbStatus.auto_sync, tab, loadTabData]);

  async function handleSaveFirebase(e) {
    e.preventDefault();
    setFbBusy(true);
    setFbFeedback({ type: '', text: '' });
    try {
      const res = await api.firebaseSaveConfig(fbUrlInput, fbAutoSync);
      await refreshFirebaseStatus();
      await loadTabData(tab);
      if (res.configured === false) {
        setFbFeedback({ type: 'ok', text: 'تم فصل المزامنة السحابية والعودة للوضع المحلي فقط.' });
      } else {
        setFbFeedback({ type: 'ok', text: `تم الربط والمزامنة مع Firebase بنجاح! (${res.last_sync_at})` });
      }
    } catch (err) {
      setFbFeedback({ type: 'err', text: err.message || 'فشل الاتصال بـ Firebase' });
    } finally {
      setFbBusy(false);
    }
  }

  async function handleManualSync() {
    setFbBusy(true);
    setFbFeedback({ type: '', text: '' });
    try {
      const res = await api.firebaseSyncNow();
      await refreshFirebaseStatus();
      await loadTabData(tab);
      setFbFeedback({ type: 'ok', text: `تمت المزامنة الآن بنجاح (${res.last_sync_at})` });
    } catch (err) {
      setFbFeedback({ type: 'err', text: err.message || 'فشل المزامنة' });
    } finally {
      setFbBusy(false);
    }
  }

  function handleLogout() {
    setStoredToken('');
    setUser(null);
    setDashboardData(null);
    setRoadmapData(null);
    setProjectData(null);
    setParallelData(null);
    setTab('dashboard');
  }

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-white text-sm">
        جاري تشغيل ORBIT CV Command Hub...
      </div>
    );
  }

  if (!user) {
    return (
      <LoginView
        onLogin={(loggedInUser) => {
          setUser(loggedInUser);
          setRoadmapMemberId(loggedInUser.role === 'instructor' ? null : loggedInUser.id);
          setTab('dashboard');
        }}
      />
    );
  }

  const navItems = [
    { id: 'dashboard', label: 'لوحة المتابعة العامة', icon: LayoutDashboard },
    { id: 'parallel', label: 'خريطة التوازي (3 شهور)', icon: ArrowLeftRight },
    { id: 'roadmap', label: 'الـ Roadmap الفردية', icon: BookOpen },
    { id: 'project', label: 'مراحل المشروع والـ GitHub', icon: Layers },
    { id: 'team', label: 'الإشراف والتواصل المباشر', icon: MessageSquare, badge: unreadCount },
  ];

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 right-0 z-40 w-72 bg-slate-950 text-slate-100 flex flex-col justify-between transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : 'translate-x-full lg:translate-x-0'
        }`}
      >
        <div>
          <div className="p-5 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white shadow-lg shadow-indigo-600/30">
                <Rocket className="w-5 h-5" />
              </div>
              <div>
                <div className="font-bold text-sm text-white">ORBIT CV Hub</div>
                <div className="text-[11px] text-cyan-400">ICMTC 2026 • Mission 2</div>
              </div>
            </div>
            <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-slate-400">
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="p-3 space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => {
                    setTab(item.id);
                    setSidebarOpen(false);
                  }}
                  className={`w-full px-3.5 py-2.5 rounded-xl text-sm font-medium flex items-center justify-between transition ${
                    active
                      ? 'bg-indigo-600 text-white shadow-md shadow-indigo-600/20'
                      : 'text-slate-300 hover:bg-slate-900 hover:text-white'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </span>
                  {item.badge > 0 && (
                    <span className="px-2 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* User Profile Footer */}
        <div className="p-4 border-t border-slate-800 space-y-3">
          <div className="flex items-center gap-3">
            <div
              className="w-10 h-10 rounded-xl flex items-center justify-center text-white font-bold text-xs shrink-0"
              style={{ backgroundColor: user.avatar_color }}
            >
              {user.name.slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="font-bold text-sm text-white truncate">{user.arabic_name}</div>
              <div className="text-[11px] text-slate-400 font-mono ltr-inline truncate">{user.email}</div>
              <div className="text-[10px] text-cyan-400 mt-0.5">
                {user.role === 'instructor' ? 'Instructor / المشرفة' : user.role === 'lead' ? 'Team Lead' : 'CV Engineer'}
              </div>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="w-full py-2 px-3 rounded-xl bg-slate-900 hover:bg-rose-950/60 border border-slate-800 hover:border-rose-700/50 text-slate-300 hover:text-rose-200 text-xs font-semibold flex items-center justify-center gap-2 transition"
          >
            <LogOut className="w-3.5 h-3.5" />
            تسجيل الخروج (تبديل الحساب)
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-4 md:px-6 py-3 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg border border-slate-200 text-slate-600"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="font-bold text-slate-800 text-sm md:text-base">
              {navItems.find((n) => n.id === tab)?.label}
            </h1>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                setFbFeedback({ type: '', text: '' });
                setFbUrlInput(fbStatus.database_url || '');
                setShowFbModal(true);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 border transition ${
                fbStatus.configured
                  ? 'bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border-emerald-200'
                  : 'bg-amber-50 hover:bg-amber-100 text-amber-800 border-amber-200'
              }`}
              title="إعدادات المزامنة السحابية مع Firebase"
            >
              {fbStatus.configured ? <Cloud className="w-3.5 h-3.5 text-emerald-600" /> : <CloudOff className="w-3.5 h-3.5 text-amber-600" />}
              <span>{fbStatus.configured ? 'متصل بـ Firebase' : 'ربط Firebase'}</span>
            </button>
            {installPrompt && (
              <button
                onClick={async () => {
                  installPrompt.prompt();
                  await installPrompt.userChoice;
                  setInstallPrompt(null);
                }}
                className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold flex items-center gap-1.5 shadow-sm"
              >
                <Download className="w-3.5 h-3.5" />
                تثبيت كتطبيق
              </button>
            )}
            <button
              onClick={() => loadTabData(tab)}
              className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold flex items-center gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              تحديث
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-6 max-w-7xl w-full mx-auto">
          {tab === 'dashboard' && (
            <DashboardView
              user={user}
              data={dashboardData}
              onNavigate={(t) => setTab(t)}
              onViewMemberRoadmap={(uid) => {
                setRoadmapMemberId(uid);
                setTab('roadmap');
              }}
              onInspectMember={(uid) => {
                setChatPeerId(uid);
                setCommSubTab('profile');
                setTab('team');
              }}
              onOpenChat={(uid) => {
                setChatPeerId(uid);
                setCommSubTab('chat');
                setTab('team');
              }}
              onRefresh={() => loadTabData('dashboard')}
            />
          )}

          {tab === 'parallel' && (
            <ParallelMatrixView
              data={parallelData}
              onJumpToStage={() => setTab('project')}
              onJumpToRoadmap={() => setTab('roadmap')}
            />
          )}

          {tab === 'roadmap' && (
            <RoadmapView
              currentUser={user}
              data={roadmapData}
              selectedMemberId={roadmapMemberId}
              onSelectMember={(uid) => setRoadmapMemberId(uid)}
              onRefresh={() => loadTabData('roadmap', roadmapMemberId)}
            />
          )}

          {tab === 'project' && (
            <ProjectView
              currentUser={user}
              data={projectData}
              onRefresh={() => loadTabData('project', roadmapMemberId, activeMode)}
            />
          )}

          {tab === 'team' && (
            <TeamCommunicationView
              currentUser={user}
              initialPeerId={chatPeerId}
              initialSubTab={commSubTab}
              onViewMemberRoadmap={(uid) => {
                setRoadmapMemberId(uid);
                setTab('roadmap');
              }}
              onUnreadUpdated={() => {
                api.me().then((res) => setUnreadCount(res.unread_messages || 0)).catch(() => {});
              }}
            />
          )}
        </main>
      </div>

      {/* Firebase Cloud Sync Modal */}
      {showFbModal && (
        <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-lg p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-amber-100 text-amber-700 flex items-center justify-center">
                  <Cloud className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="font-bold text-slate-900 text-sm">المزامنة السحابية على Firebase</h3>
                  <p className="text-[11px] text-slate-500">ربط كل أجهزة الفريق بنفس الداتا عبر Firebase Realtime Database</p>
                </div>
              </div>
              <button onClick={() => setShowFbModal(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleSaveFirebase} className="space-y-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  رابط Firebase Realtime Database (URL):
                </label>
                <input
                  type="text"
                  dir="ltr"
                  value={fbUrlInput}
                  onChange={(e) => setFbUrlInput(e.target.value)}
                  placeholder="https://orbit-cv-hub-default-rtdb.firebaseio.com"
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 text-xs font-mono focus:ring-2 focus:ring-indigo-500 outline-none"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  تجيبه من Firebase Console ← Realtime Database (انسخ الرابط وحطه هنا، وفي كل جهاز من التيم).
                </p>
              </div>

              <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fbAutoSync}
                  onChange={(e) => setFbAutoSync(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600"
                />
                تفعيل المزامنة التلقائية مع السحابة كل 15 ثانية وعند أي تعديل
              </label>

              {fbStatus.last_sync_at && (
                <div className="text-[11px] text-slate-500 bg-slate-50 rounded-lg px-3 py-1.5 border border-slate-200">
                  آخر مزامنة ناجحة: <strong className="ltr-inline">{fbStatus.last_sync_at}</strong>
                </div>
              )}

              {fbFeedback.text && (
                <div
                  className={`rounded-xl px-3 py-2 text-xs flex items-center gap-2 border ${
                    fbFeedback.type === 'ok'
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : 'bg-rose-50 border-rose-200 text-rose-800'
                  }`}
                >
                  {fbFeedback.type === 'ok' ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
                  <span>{fbFeedback.text}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100">
                <div className="flex gap-2">
                  <button
                    type="submit"
                    disabled={fbBusy}
                    className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white text-xs font-bold"
                  >
                    {fbBusy ? 'جاري الاتصال...' : 'حفظ ومزامنة الآن'}
                  </button>
                  {fbStatus.configured && (
                    <button
                      type="button"
                      disabled={fbBusy}
                      onClick={handleManualSync}
                      className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-bold"
                    >
                      مزامنة يدوية
                    </button>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => setShowFbModal(false)}
                  className="px-3 py-2 rounded-xl text-xs text-slate-600 hover:bg-slate-100"
                >
                  إغلاق
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
