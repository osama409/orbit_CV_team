import React, { useEffect, useState } from 'react';
import { Lock, Mail, Rocket, ShieldCheck, KeyRound, ChevronDown, ChevronUp, Cloud, CheckCircle2 } from 'lucide-react';
import { api, resolveFirebaseUrl, setStoredToken } from '../api';

export default function LoginView({ onLogin }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [demoAccounts, setDemoAccounts] = useState([]);
  const [defaultPasswords, setDefaultPasswords] = useState(null);
  const [showTestAccounts, setShowTestAccounts] = useState(true);
  const [fbConnectedUrl, setFbConnectedUrl] = useState('');
  const [fbDraft, setFbDraft] = useState('');
  const [fbMsg, setFbMsg] = useState('');

  useEffect(() => {
    api.demoAccounts()
      .then((res) => {
        setDemoAccounts(res.accounts || []);
        setDefaultPasswords(res.default_passwords || null);
      })
      .catch(() => {});
    resolveFirebaseUrl().then((url) => {
      setFbConnectedUrl(url);
      setFbDraft(url);
    });
  }, []);

  async function handleSaveFirebaseOnLogin(e) {
    e.preventDefault();
    setFbMsg('');
    try {
      const res = await api.firebaseSaveConfig(fbDraft);
      setFbConnectedUrl(res.database_url || '');
      setFbMsg(res.configured ? 'تم ربط Firebase بنجاح ✓' : 'تم فصل Firebase');
    } catch (err) {
      setFbMsg(err.message || 'فشل الاتصال بـ Firebase');
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setStoredToken(res.token);
      onLogin(res.user);
    } catch (err) {
      setError(err.message || 'فشل تسجيل الدخول');
    } finally {
      setLoading(false);
    }
  }

  function quickFill(acc) {
    setEmail(acc.email);
    setPassword(acc.role === 'instructor' ? (defaultPasswords?.instructor || 'Asmaa@2026') : (defaultPasswords?.team_members || 'Orbit@2026'));
    setError('');
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-indigo-950 flex flex-col items-center justify-center p-4 md:p-8">
      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-6 bg-white rounded-2xl shadow-2xl p-6 md:p-8 border border-slate-200 space-y-5">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-lg shadow-indigo-600/30">
              <Rocket className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">ORBIT CV Team Web</h1>
              <p className="text-xs text-slate-500">منصة التعلّم والتنفيذ الجماعي — مسابقة ICMTC 2026</p>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-1.5">
                البريد الإلكتروني (Email)
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  dir="ltr"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@orbit.local"
                  className="w-full pr-10 pl-3 py-2.5 rounded-xl border border-slate-300 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none text-sm"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-1.5">
                كلمة المرور (Password)
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  dir="ltr"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full pr-10 pl-3 py-2.5 rounded-xl border border-slate-300 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none text-sm"
                />
              </div>
            </div>

            {error && (
              <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl px-3.5 py-2.5 text-sm">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white font-semibold text-sm shadow-lg shadow-indigo-600/20 transition"
            >
              {loading ? 'جاري الدخول...' : 'تسجيل الدخول إلى المنصة'}
            </button>
          </form>

          {/* Direct Firebase connection status */}
          <div className="pt-4 border-t border-slate-100 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-slate-700 flex items-center gap-1.5">
                <Cloud className={`w-4 h-4 ${fbConnectedUrl ? 'text-emerald-600' : 'text-amber-500'}`} />
                حالة قاعدة Firebase السحابية:
              </span>
              {fbConnectedUrl ? (
                <span className="text-emerald-700 font-semibold inline-flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> متصلة
                </span>
              ) : (
                <span className="text-amber-600 font-semibold">غير مربوطة بعد</span>
              )}
            </div>
            {!fbConnectedUrl && (
              <form onSubmit={handleSaveFirebaseOnLogin} className="flex gap-1.5">
                <input
                  type="text"
                  dir="ltr"
                  value={fbDraft}
                  onChange={(e) => setFbDraft(e.target.value)}
                  placeholder="https://...-default-rtdb.firebaseio.com"
                  className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs font-mono"
                />
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-xs font-bold shrink-0"
                >
                  ربط
                </button>
              </form>
            )}
            {fbMsg && <div className="text-[11px] text-indigo-700">{fbMsg}</div>}
          </div>

          <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              فريق واحد: Roadmap + 6 Stages
            </span>
            <span>7 مهندسين + 1 مشرفة</span>
          </div>
        </div>

        {/* Test Accounts Directory */}
        <div className="lg:col-span-6 bg-slate-900/90 backdrop-blur border border-slate-700/80 rounded-2xl p-5 md:p-6 text-slate-100 shadow-2xl">
          <button
            type="button"
            onClick={() => setShowTestAccounts(!showTestAccounts)}
            className="w-full flex items-center justify-between text-right"
          >
            <div className="flex items-center gap-2.5">
              <KeyRound className="w-5 h-5 text-cyan-400" />
              <div>
                <h2 className="text-sm font-bold text-white">حسابات الفريق والمشرفة</h2>
                <p className="text-xs text-slate-400">اضغط على أي حساب لتعبئة الإيميل والباسورد وتجربته فوراً</p>
              </div>
            </div>
            {showTestAccounts ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
          </button>

          {showTestAccounts && (
            <div className="mt-4 space-y-2 max-h-[380px] overflow-y-auto pl-1">
              {defaultPasswords && (
                <div className="bg-slate-800/80 border border-slate-700 rounded-xl p-2.5 text-xs text-slate-300 flex flex-wrap gap-3 justify-between">
                  <span>باسورد المعيدة: <code className="text-amber-300 ltr-inline font-mono">{defaultPasswords.instructor}</code></span>
                  <span>باسورد أعضاء التيم: <code className="text-cyan-300 ltr-inline font-mono">{defaultPasswords.team_members}</code></span>
                </div>
              )}

              {demoAccounts.map((acc) => (
                <button
                  key={acc.id}
                  type="button"
                  onClick={() => quickFill(acc)}
                  className="w-full text-right p-2.5 rounded-xl bg-slate-800/60 hover:bg-slate-800 border border-slate-700/70 hover:border-cyan-500/60 transition flex items-center justify-between gap-3 group"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span
                      className="w-8 h-8 rounded-lg flex items-center justify-center text-white text-xs font-bold shrink-0"
                      style={{ backgroundColor: acc.avatar_color }}
                    >
                      {acc.name.slice(0, 2).toUpperCase()}
                    </span>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-white truncate">{acc.arabic_name}</span>
                        <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                          acc.role === 'instructor'
                            ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                            : acc.role === 'lead'
                            ? 'bg-blue-500/20 text-blue-300 border border-blue-500/30'
                            : 'bg-slate-700 text-slate-300'
                        }`}>
                          {acc.role === 'instructor' ? 'المشرفة / Instructor' : acc.role === 'lead' ? 'Team Lead' : 'Member'}
                        </span>
                      </div>
                      <div className="text-xs text-cyan-300 font-mono ltr-inline truncate">{acc.email}</div>
                    </div>
                  </div>
                  <span className="text-xs text-slate-400 group-hover:text-cyan-300 shrink-0">تعبئة ←</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
