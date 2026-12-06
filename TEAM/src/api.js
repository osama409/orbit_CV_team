// Direct Browser -> Firebase Realtime Database API client for TEAM Web App.
// Compatible with the exact same /orbit_hub Firebase RTDB schema used by the desktop app.

import {
  AUTH_SALT,
  SEED_MODULES,
  SEED_STAGES,
  SEED_TASKS,
  SEED_TOPICS,
  SEED_USERS,
} from './seedData';

const FB_URL_STORAGE_KEY = 'orbit_team_firebase_url';
const SESSION_USER_KEY = 'orbit_team_session_uid';
const LOCAL_CACHE_KEY = 'orbit_team_local_store_v1';

export function getStoredToken() {
  return localStorage.getItem(SESSION_USER_KEY) || '';
}

export function setStoredToken(token) {
  if (token) localStorage.setItem(SESSION_USER_KEY, token);
  else localStorage.removeItem(SESSION_USER_KEY);
}

export function normalizeFirebaseUrl(raw) {
  let url = (raw || '').trim();
  if (!url) return '';
  if (!url.startsWith('http://') && !url.startsWith('https://')) {
    url = 'https://' + url;
  }
  url = url.replace(/\/+$/, '');
  for (const suffix of ['/orbit_hub.json', '.json', '/orbit_hub']) {
    if (url.endsWith(suffix)) {
      url = url.slice(0, -suffix.length).replace(/\/+$/, '');
    }
  }
  return url;
}

// Pure JS SHA-256 fallback so login works even over non-HTTPS LAN IPs
function sha256Fallback(ascii) {
  const rightRotate = (value, amount) => (value >>> amount) | (value << (32 - amount));
  const mathPow = Math.pow;
  const maxWord = mathPow(2, 32);
  let result = '';
  const words = [];
  const asciiBitLength = ascii.length * 8;
  const hash = [];
  const k = [];
  let primeCounter = 0;
  const isComposite = {};
  for (let candidate = 2; primeCounter < 64; candidate++) {
    if (!isComposite[candidate]) {
      for (let i = 0; i < 313; i += candidate) isComposite[i] = candidate;
      hash[primeCounter] = (mathPow(candidate, 0.5) * maxWord) | 0;
      k[primeCounter++] = (mathPow(candidate, 1 / 3) * maxWord) | 0;
    }
  }
  ascii += '\x80';
  while ((ascii.length % 64) - 56) ascii += '\x00';
  for (let i = 0; i < ascii.length; i++) {
    const j = ascii.charCodeAt(i);
    words[i >> 2] |= j << (((3 - i) % 4) * 8);
  }
  words[words.length] = (asciiBitLength / maxWord) | 0;
  words[words.length] = asciiBitLength;
  for (let j = 0; j < words.length; ) {
    const w = words.slice(j, (j += 16));
    const oldHash = hash.slice(0);
    for (let i = 0; i < 64; i++) {
      const w15 = w[i - 15], w2 = w[i - 2];
      const a = hash[0], e = hash[4];
      const temp1 =
        hash[7] +
        (rightRotate(e, 6) ^ rightRotate(e, 11) ^ rightRotate(e, 25)) +
        ((e & hash[5]) ^ (~e & hash[6])) +
        k[i] +
        (w[i] =
          i < 16
            ? w[i]
            : (w[i - 16] +
                (rightRotate(w15, 7) ^ rightRotate(w15, 18) ^ (w15 >>> 3)) +
                w[i - 7] +
                (rightRotate(w2, 17) ^ rightRotate(w2, 19) ^ (w2 >>> 10))) |
              0);
      const temp2 =
        (rightRotate(a, 2) ^ rightRotate(a, 13) ^ rightRotate(a, 22)) +
        ((a & hash[1]) ^ (a & hash[2]) ^ (hash[1] & hash[2]));
      hash.unshift((temp1 + temp2) | 0);
      hash.pop();
      hash[4] = (hash[4] + temp1) | 0;
    }
    for (let i = 0; i < 8; i++) hash[i] = (hash[i] + oldHash[i]) | 0;
  }
  for (let i = 0; i < 8; i++) {
    for (let j = 3; j + 1; j--) {
      const b = (hash[i] >> (j * 8)) & 255;
      result += (b < 16 ? '0' : '') + b.toString(16);
    }
  }
  return result;
}

async function sha256Hex(text) {
  try {
    if (window.crypto?.subtle) {
      const bytes = new TextEncoder().encode(text);
      const buf = await window.crypto.subtle.digest('SHA-256', bytes);
      return Array.from(new Uint8Array(buf))
        .map((b) => b.toString(16).padStart(2, '0'))
        .join('');
    }
  } catch {
    // Fallback below
  }
  return sha256Fallback(text);
}

function utcNow() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}:${pad(d.getUTCSeconds())}`;
}

function newSyncUid() {
  if (window.crypto?.randomUUID) return window.crypto.randomUUID().replace(/-/g, '');
  return `${Date.now().toString(16)}${Math.random().toString(16).slice(2, 14)}`;
}

function safeFbKey(raw) {
  return raw
    .replace(/\./g, '_dot_')
    .replace(/@/g, '_at_')
    .replace(/#/g, '_hash_')
    .replace(/\$/g, '_dlr_')
    .replace(/\[/g, '_')
    .replace(/\]/g, '_')
    .replace(/\//g, '_');
}

function sanitizeUser(u) {
  if (!u) return null;
  const { pw_hash, ...rest } = u;
  return rest;
}

function getCurrentUserFromToken() {
  const uid = Number(getStoredToken());
  if (!uid) return null;
  const found = SEED_USERS.find((u) => u.id === uid);
  return found ? sanitizeUser(found) : null;
}

function userByEmail(email) {
  if (!email) return null;
  return SEED_USERS.find((u) => u.email.toLowerCase() === email.toLowerCase()) || null;
}

function getConfiguredUrlSync() {
  return normalizeFirebaseUrl(localStorage.getItem(FB_URL_STORAGE_KEY) || '');
}

let bootConfigLoaded = false;
export async function resolveFirebaseUrl() {
  // 1. Check ?fb=... query param
  const params = new URLSearchParams(window.location.search);
  const qp = normalizeFirebaseUrl(params.get('fb') || '');
  if (qp) {
    localStorage.setItem(FB_URL_STORAGE_KEY, qp);
    return qp;
  }
  // 2. Check localStorage
  const stored = getConfiguredUrlSync();
  if (stored) return stored;

  // 3. Check static ./firebase-config.json committed in TEAM/public/
  if (!bootConfigLoaded) {
    bootConfigLoaded = true;
    try {
      const res = await fetch('./firebase-config.json', { cache: 'no-store' });
      if (res.ok) {
        const cfg = await res.json();
        const url = normalizeFirebaseUrl(cfg?.database_url || '');
        if (url) {
          localStorage.setItem(FB_URL_STORAGE_KEY, url);
          return url;
        }
      }
    } catch {
      // ignore
    }
  }
  return '';
}

function loadLocalFallbackStore() {
  try {
    const raw = localStorage.getItem(LOCAL_CACHE_KEY);
    if (raw) return JSON.parse(raw);
  } catch {
    // ignore
  }
  return buildInitialStore();
}

function saveLocalFallbackStore(store) {
  try {
    localStorage.setItem(LOCAL_CACHE_KEY, JSON.stringify(store));
  } catch {
    // ignore
  }
}

function buildInitialStore() {
  const now = utcNow();
  const announcements = {
    seed_ann_1: {
      sync_uid: 'seed_ann_1',
      author_email: 'asmaa.ibrahim@orbit.local',
      title: 'انطلاق خطة الـ 3 شهور — تيم الـ Computer Vision (فريق واحد)',
      body: 'أهلاً يا شباب! شغالين كلنا كفريق واحد في كل مراحل المشروع سوا بالتوازي مع الـ Roadmap. أي خطوة تخلصوها ارفعوا تحتها لينك الـ GitHub أو الشغل العملي عشان أراجعها معاكم أول بأول.',
      priority: 'important',
      created_at: now,
    },
  };
  const direct_messages = {};
  for (const u of SEED_USERS) {
    if (u.role !== 'instructor') {
      const suid = `seed_welcome_${u.id}`;
      direct_messages[suid] = {
        sync_uid: suid,
        sender_email: 'asmaa.ibrahim@orbit.local',
        recipient_email: u.email,
        body: `أهلاً يا ${u.name}! أول ما تبدأ في الأسبوع الأول من الـ Roadmap أو تجهيز المرحلة الأولى مع الفريق، ابعتلي هنا لو وقف معاك أي جزء أو ارفع اللينك للمراجعة.`,
        is_read: 0,
        created_at: now,
      };
    }
  }
  return {
    topic_progress: {},
    project_tasks: {},
    task_submissions: {},
    comments: {},
    direct_messages,
    announcements,
  };
}

let cachedStore = null;
let lastSyncAt = '';
let lastSyncError = '';

async function fetchStore() {
  const fbUrl = await resolveFirebaseUrl();
  if (!fbUrl) {
    if (!cachedStore) cachedStore = loadLocalFallbackStore();
    return cachedStore;
  }

  const res = await fetch(`${fbUrl}/orbit_hub.json`, { cache: 'no-store' });
  if (res.status === 401 || res.status === 403) {
    throw new Error('Firebase رفض القراءة (Permission Denied). تأكد من تعديل Rules إلى read: true و write: true.');
  }
  if (!res.ok) {
    throw new Error(`خطأ من Firebase (${res.status})`);
  }
  const remote = (await res.json()) || {};

  // Seed announcements/welcome messages if brand new database
  const initDefaults = buildInitialStore();
  const seedAnns = {};
  const seedMsgs = {};
  const remAnns = remote.announcements || {};
  const remMsgs = remote.direct_messages || {};

  if (Object.keys(remAnns).length === 0) {
    Object.assign(seedAnns, initDefaults.announcements);
    await patchFirebaseSection(fbUrl, 'announcements', seedAnns);
  }
  if (Object.keys(remMsgs).length === 0) {
    Object.assign(seedMsgs, initDefaults.direct_messages);
    await patchFirebaseSection(fbUrl, 'direct_messages', seedMsgs);
  }

  cachedStore = {
    topic_progress: remote.topic_progress || {},
    project_tasks: remote.project_tasks || {},
    task_submissions: remote.task_submissions || {},
    comments: remote.comments || {},
    direct_messages: { ...seedMsgs, ...remMsgs },
    announcements: { ...seedAnns, ...remAnns },
  };
  lastSyncAt = utcNow();
  lastSyncError = '';
  saveLocalFallbackStore(cachedStore);
  return cachedStore;
}

async function patchFirebaseSection(fbUrl, section, payload) {
  const res = await fetch(`${fbUrl}/orbit_hub/${section}.json`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (res.status === 401 || res.status === 403) {
    throw new Error('Firebase رفض الكتابة (Permission Denied). تأكد من أن Rules تسمح بـ write: true.');
  }
  if (!res.ok) {
    throw new Error(`فشل الحفظ في Firebase (${res.status})`);
  }
}

async function writeSection(section, payload) {
  if (!cachedStore) cachedStore = loadLocalFallbackStore();
  cachedStore[section] = { ...(cachedStore[section] || {}), ...payload };
  saveLocalFallbackStore(cachedStore);

  const fbUrl = await resolveFirebaseUrl();
  if (fbUrl) {
    await patchFirebaseSection(fbUrl, section, payload);
    lastSyncAt = utcNow();
    lastSyncError = '';
  }
}

// Compute member roadmap stats from store
function computeMemberRoadmapStats(store, user) {
  const tpMap = store.topic_progress || {};
  const total = SEED_TOPICS.length;
  let completed = 0;
  let in_progress = 0;
  let core_total = 0;
  let core_completed = 0;
  let links_submitted = 0;
  let approved_topics = 0;
  let pending_reviews = 0;

  const modTrackById = Object.fromEntries(SEED_MODULES.map((m) => [m.id, m.track_type]));

  for (const t of SEED_TOPICS) {
    const key = safeFbKey(`${user.email}__${t.topic_key}`);
    const rec = tpMap[key] || {};
    const st = rec.status || 'not_started';
    const rev = rec.review_status || 'none';
    const isCore = modTrackById[t.module_id] === 'core_roadmap';

    if (st === 'completed') completed++;
    else if (st === 'in_progress') in_progress++;
    if (isCore) {
      core_total++;
      if (st === 'completed') core_completed++;
    }
    if ((rec.submission_link || '').trim()) links_submitted++;
    if (rev === 'approved') approved_topics++;
    if (rev === 'pending') pending_reviews++;
  }

  return {
    total_topics: total,
    completed_topics: completed,
    in_progress_topics: in_progress,
    progress_pct: total ? Math.round((completed / total) * 100) : 0,
    core_total,
    core_completed,
    core_progress_pct: core_total ? Math.round((core_completed / core_total) * 100) : 0,
    links_submitted,
    approved_topics,
    pending_reviews,
  };
}

function getMergedTasks(store) {
  const remoteTasks = store.project_tasks || {};
  const subsList = Object.values(store.task_submissions || {});
  const cmtsList = Object.values(store.comments || {});

  return SEED_TASKS.map((t) => {
    const rt = remoteTasks[safeFbKey(t.code)] || {};
    const mod = SEED_MODULES.find((m) => m.module_code === t.parallel_module_code);
    const submissions = subsList
      .filter((s) => s.task_code === t.code)
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
      .map((s, idx) => {
        const u = userByEmail(s.user_email);
        return {
          ...s,
          id: s.sync_uid || `sub-${idx}`,
          user_id: u?.id || 0,
          user_name: u?.name || s.user_email,
          user_arabic_name: u?.arabic_name || s.user_email,
        };
      });

    const comments = cmtsList
      .filter((c) => c.target_type === 'task' && c.target_key === t.code)
      .sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''))
      .map((c, idx) => {
        const au = userByEmail(c.author_email);
        return {
          ...c,
          id: c.sync_uid || `cmt-${idx}`,
          author_name: au?.name || c.author_email,
          author_arabic_name: au?.arabic_name || c.author_email,
          author_role: au?.role || 'member',
        };
      });

    return {
      ...t,
      status: rt.status || 'todo',
      progress_pct: rt.progress_pct !== undefined ? Number(rt.progress_pct) : 0,
      updated_at: rt.updated_at || '',
      squad_id: 'unified_team',
      squad_label_ar: 'فريق واحد: كلنا الـ 7 معاً',
      parallel_module_title_ar: mod?.title_ar || '',
      submissions,
      comments,
    };
  });
}

function computeProjectOverview(tasks) {
  const totalStageWeight = SEED_STAGES.reduce((acc, s) => acc + s.weight_pct, 0) || 100;
  let overall = 0;

  const stages = SEED_STAGES.map((s) => {
    const stTasks = tasks.filter((t) => t.stage_id === s.id);
    const tWeight = stTasks.reduce((acc, t) => acc + t.weight_pct, 0) || 100;
    const stPct = stTasks.length
      ? stTasks.reduce((acc, t) => acc + t.progress_pct * t.weight_pct, 0) / tWeight
      : 0;
    overall += stPct * (s.weight_pct / totalStageWeight);
    return {
      ...s,
      progress_pct: Math.round(stPct * 10) / 10,
      total_tasks: stTasks.length,
      done_tasks: stTasks.filter((t) => t.status === 'done').length,
    };
  });

  const unifiedPct = tasks.length
    ? Math.round((tasks.reduce((a, t) => a + t.progress_pct, 0) / tasks.length) * 10) / 10
    : 0;

  return {
    overall_progress_pct: Math.round(overall * 10) / 10,
    total_tasks: tasks.length,
    done_tasks: tasks.filter((t) => t.status === 'done').length,
    stages,
    squads: [
      {
        squad_id: 'unified_team',
        squad_name: 'فريق واحد: كلنا الـ 7 معاً',
        total_tasks: tasks.length,
        done_tasks: tasks.filter((t) => t.status === 'done').length,
        progress_pct: unifiedPct,
      },
    ],
  };
}

function countUnread(store, userEmail) {
  const msgs = Object.values(store.direct_messages || {});
  return msgs.filter(
    (m) => m.recipient_email?.toLowerCase() === userEmail.toLowerCase() && !m.is_read
  ).length;
}

export const api = {
  demoAccounts: async () => ({
    accounts: SEED_USERS.map((u) => sanitizeUser(u)),
    default_passwords: {
      instructor: 'Asmaa@2026',
      team_members: 'Orbit@2026',
    },
  }),

  login: async (email, password) => {
    const user = userByEmail((email || '').trim());
    if (!user) throw new Error('البريد الإلكتروني أو كلمة المرور غير صحيحة');
    const hashed = await sha256Hex(`${AUTH_SALT}:${password}`);
    if (hashed !== user.pw_hash) {
      throw new Error('البريد الإلكتروني أو كلمة المرور غير صحيحة');
    }
    setStoredToken(String(user.id));
    return { token: String(user.id), user: sanitizeUser(user) };
  },

  me: async () => {
    const user = getCurrentUserFromToken();
    if (!user) throw new Error('Not authenticated');
    const store = await fetchStore();
    return {
      user,
      unread_messages: countUnread(store, user.email),
      team_structure_mode: 'unified',
    };
  },

  firebaseStatus: async () => {
    const url = await resolveFirebaseUrl();
    return {
      configured: !!url,
      database_url: url,
      auto_sync: true,
      last_sync_at: lastSyncAt,
      last_error: lastSyncError,
    };
  },

  firebaseSaveConfig: async (database_url) => {
    const clean = normalizeFirebaseUrl(database_url);
    if (!clean) {
      localStorage.removeItem(FB_URL_STORAGE_KEY);
      return { configured: false, database_url: '', message: 'تم فصل المزامنة السحابية.' };
    }
    const testRes = await fetch(`${clean}/orbit_hub/meta.json`, { cache: 'no-store' });
    if (testRes.status === 401 || testRes.status === 403) {
      throw new Error('Firebase رفض الاتصال (Permission Denied). تأكد من تعديل Rules إلى read: true و write: true.');
    }
    if (!testRes.ok) {
      throw new Error(`تعذر الاتصال بـ Firebase (${testRes.status}). تأكد من صحة الرابط.`);
    }
    localStorage.setItem(FB_URL_STORAGE_KEY, clean);
    await fetchStore();
    await patchFirebaseSection(clean, 'meta', { last_sync_at: utcNow(), version: 'team-web-1.0' });
    return { configured: true, database_url: clean, last_sync_at: utcNow() };
  },

  firebaseSyncNow: async () => {
    await fetchStore();
    return { synced: true, last_sync_at: utcNow() };
  },

  dashboard: async () => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const tasks = getMergedTasks(store);
    const project = computeProjectOverview(tasks);
    const teamMembers = SEED_USERS.filter((u) => u.role !== 'instructor');
    const msgs = Object.values(store.direct_messages || {});

    let sumRoadmap = 0;
    const members = teamMembers.map((m) => {
      const rm = computeMemberRoadmapStats(store, m);
      sumRoadmap += rm.progress_pct;
      const subs = Object.values(store.task_submissions || {}).filter(
        (s) => s.user_email?.toLowerCase() === m.email.toLowerCase()
      );
      const unreadFromMember = msgs.filter(
        (dm) =>
          dm.sender_email?.toLowerCase() === m.email.toLowerCase() &&
          dm.recipient_email?.toLowerCase() === me?.email.toLowerCase() &&
          !dm.is_read
      ).length;
      return {
        ...sanitizeUser(m),
        roadmap: rm,
        task_submissions_count: subs.length,
        unread_from_member: unreadFromMember,
      };
    });

    const pending_task_submissions = tasks
      .flatMap((t) =>
        t.submissions
          .filter((s) => s.review_status === 'pending')
          .map((s) => ({
            ...s,
            task_code: t.code,
            task_title_ar: t.title_ar,
          }))
      )
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));

    const pending_topic_submissions = [];
    for (const m of teamMembers) {
      for (const t of SEED_TOPICS) {
        const rec = (store.topic_progress || {})[safeFbKey(`${m.email}__${t.topic_key}`)];
        if (rec && rec.review_status === 'pending') {
          const mod = SEED_MODULES.find((md) => md.id === t.module_id);
          pending_topic_submissions.push({
            id: `${m.id}-${t.id}`,
            user_id: m.id,
            topic_id: t.id,
            user_name: m.name,
            user_arabic_name: m.arabic_name,
            topic_title: t.title,
            module_title_ar: mod?.title_ar || '',
            submission_link: rec.submission_link,
            updated_at: rec.updated_at,
          });
        }
      }
    }

    const announcements = Object.values(store.announcements || {})
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
      .slice(0, 5)
      .map((a, idx) => {
        const au = userByEmail(a.author_email);
        return {
          ...a,
          id: a.sync_uid || `ann-${idx}`,
          author_name: au?.name || a.author_email,
          author_arabic_name: au?.arabic_name || a.author_email,
        };
      });

    return {
      team_structure_mode: 'unified',
      project,
      team_roadmap_avg_pct: teamMembers.length ? Math.round((sumRoadmap / teamMembers.length) * 10) / 10 : 0,
      members,
      pending_task_submissions,
      pending_topic_submissions,
      announcements,
    };
  },

  parallelMatrix: async () => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const tasks = getMergedTasks(store);
    const targetUser = me?.role === 'instructor' ? SEED_USERS.find((u) => u.role === 'lead') : SEED_USERS.find((u) => u.id === me?.id);

    const monthDefs = [
      { month: 1, title_ar: 'الشهر الأول (الأسابيع 1–4): التأسيس + الداتاسيت + الأساس النظري والـ Baseline' },
      { month: 2, title_ar: 'الشهر الثاني (الأسابيع 5–8): كشف الأجسام الصغيرة + Geo-ref + Edge Pi 5 & MAVLink' },
      { month: 3, title_ar: 'الشهر الثالث (الأسابيع 9–12): الدمج الكامل + محاكاة SITL + التجارب الميدانية' },
    ];

    const months = monthDefs.map((md) => {
      const mStages = SEED_STAGES.filter((s) => {
        const sm = s.stage_number <= 2 ? 1 : s.stage_number <= 4 ? 2 : 3;
        return sm === md.month;
      }).map((s) => {
        const stTasks = tasks.filter((t) => t.stage_id === s.id);
        const tWeight = stTasks.reduce((a, t) => a + t.weight_pct, 0) || 100;
        const stPct = stTasks.length
          ? Math.round((stTasks.reduce((a, t) => a + t.progress_pct * t.weight_pct, 0) / tWeight) * 10) / 10
          : 0;
        const linked_modules = SEED_MODULES.filter((mod) => mod.linked_stage_id === s.id).map((mod) => {
          const modTopics = SEED_TOPICS.filter((tp) => tp.module_id === mod.id);
          const done = modTopics.filter((tp) => {
            const rec = (store.topic_progress || {})[safeFbKey(`${targetUser.email}__${tp.topic_key}`)];
            return rec?.status === 'completed';
          }).length;
          return {
            ...mod,
            total_topics: modTopics.length,
            done_topics: done,
            pct: modTopics.length ? Math.round((done / modTopics.length) * 100) : 0,
          };
        });
        return { ...s, progress_pct: stPct, tasks: stTasks, linked_modules };
      });
      return { ...md, stages: mStages };
    });

    return { months };
  },

  roadmap: async (memberId) => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    let target = memberId
      ? SEED_USERS.find((u) => u.id === Number(memberId))
      : me?.role === 'instructor'
      ? SEED_USERS.find((u) => u.role === 'lead')
      : SEED_USERS.find((u) => u.id === me?.id);
    if (!target) target = SEED_USERS[1];

    const allComments = Object.values(store.comments || {});
    const modules = SEED_MODULES.map((mod) => {
      const stage = SEED_STAGES.find((s) => s.id === mod.linked_stage_id);
      const modTopics = SEED_TOPICS.filter((tp) => tp.module_id === mod.id).map((tp) => {
        const rec = (store.topic_progress || {})[safeFbKey(`${target.email}__${tp.topic_key}`)] || {};
        const comments = allComments
          .filter(
            (c) =>
              c.target_type === 'topic' &&
              c.target_key === tp.topic_key &&
              c.subject_email?.toLowerCase() === target.email.toLowerCase()
          )
          .sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''))
          .map((c, idx) => {
            const au = userByEmail(c.author_email);
            return {
              ...c,
              id: c.sync_uid || `tc-${idx}`,
              author_name: au?.name || c.author_email,
              author_arabic_name: au?.arabic_name || c.author_email,
              author_role: au?.role || 'member',
            };
          });
        return {
          ...tp,
          status: rec.status || 'not_started',
          submission_link: rec.submission_link || '',
          submission_note: rec.submission_note || '',
          review_status: rec.review_status || 'none',
          instructor_feedback: rec.instructor_feedback || '',
          updated_at: rec.updated_at || '',
          comments,
        };
      });

      const done = modTopics.filter((t) => t.status === 'completed').length;
      return {
        ...mod,
        stage_number: stage?.stage_number,
        linked_stage_title_ar: stage?.title_ar,
        topics: modTopics,
        total_topics: modTopics.length,
        completed_topics: done,
        progress_pct: modTopics.length ? Math.round((done / modTopics.length) * 100) : 0,
      };
    });

    return {
      viewing_member: sanitizeUser(target),
      summary: computeMemberRoadmapStats(store, target),
      modules,
      members: SEED_USERS.filter((u) => u.role !== 'instructor').map((u) => sanitizeUser(u)),
    };
  },

  updateTopicProgress: async (topicId, payload) => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const targetUid = payload.user_id || me.id;
    if (targetUid !== me.id && me.role !== 'instructor' && me.role !== 'lead') {
      throw new Error('غير مسموح بتعديل تقدم عضو آخر');
    }
    const targetUser = SEED_USERS.find((u) => u.id === targetUid);
    const topic = SEED_TOPICS.find((t) => t.id === topicId);
    if (!targetUser || !topic) throw new Error('Topic not found');

    const fbKey = safeFbKey(`${targetUser.email}__${topic.topic_key}`);
    const existing = (store.topic_progress || {})[fbKey] || {};
    const now = utcNow();

    const newStatus = payload.status !== undefined ? payload.status : existing.status || 'not_started';
    const newLink =
      payload.submission_link !== undefined ? payload.submission_link.trim() : existing.submission_link || '';
    const newNote =
      payload.submission_note !== undefined ? payload.submission_note.trim() : existing.submission_note || '';

    let newReview = existing.review_status || 'none';
    let newReviewedAt = existing.reviewed_at || '';
    if (payload.submission_link !== undefined) {
      newReview = newLink ? 'pending' : 'none';
      newReviewedAt = now;
    }

    await writeSection('topic_progress', {
      [fbKey]: {
        user_email: targetUser.email,
        topic_key: topic.topic_key,
        status: newStatus,
        submission_link: newLink,
        submission_note: newNote,
        review_status: newReview,
        instructor_feedback: existing.instructor_feedback || '',
        updated_at: now,
        reviewed_at: newReviewedAt,
      },
    });

    return { ok: true, summary: computeMemberRoadmapStats(cachedStore, targetUser) };
  },

  reviewTopic: async (payload) => {
    const me = getCurrentUserFromToken();
    if (me?.role !== 'instructor') throw new Error('مراجعة النقاط متاحة لم. أسماء إبراهيم فقط');
    const store = await fetchStore();
    const targetUser = SEED_USERS.find((u) => u.id === payload.user_id);
    const topic = SEED_TOPICS.find((t) => t.id === payload.topic_id);
    if (!targetUser || !topic) throw new Error('Topic not found');

    const fbKey = safeFbKey(`${targetUser.email}__${topic.topic_key}`);
    const existing = (store.topic_progress || {})[fbKey] || {};
    const now = utcNow();

    await writeSection('topic_progress', {
      [fbKey]: {
        user_email: targetUser.email,
        topic_key: topic.topic_key,
        status: existing.status || 'not_started',
        submission_link: existing.submission_link || '',
        submission_note: existing.submission_note || '',
        review_status: payload.review_status,
        instructor_feedback: (payload.instructor_feedback || '').trim(),
        updated_at: existing.updated_at || now,
        reviewed_at: now,
      },
    });
    return { ok: true };
  },

  project: async () => {
    const store = await fetchStore();
    const tasks = getMergedTasks(store);
    const overview = computeProjectOverview(tasks);
    const stages = SEED_STAGES.map((s) => {
      const stTasks = tasks.filter((t) => t.stage_id === s.id);
      const tWeight = stTasks.reduce((a, t) => a + t.weight_pct, 0) || 100;
      const stPct = stTasks.length
        ? Math.round((stTasks.reduce((a, t) => a + t.progress_pct * t.weight_pct, 0) / tWeight) * 10) / 10
        : 0;
      return {
        ...s,
        progress_pct: stPct,
        done_tasks: stTasks.filter((t) => t.status === 'done').length,
        total_tasks: stTasks.length,
        tasks: stTasks,
      };
    });
    return {
      team_structure_mode: 'unified',
      overview,
      stages,
      members: SEED_USERS.filter((u) => u.role !== 'instructor').map((u) => sanitizeUser(u)),
    };
  },

  updateTaskProgress: async (taskId, payload) => {
    const store = await fetchStore();
    const tasks = getMergedTasks(store);
    const task = tasks.find((t) => t.id === taskId);
    if (!task) throw new Error('Task not found');

    let newStatus = payload.status !== undefined ? payload.status : task.status;
    let newPct = payload.progress_pct !== undefined ? Number(payload.progress_pct) : task.progress_pct;

    if (payload.status === 'done' && payload.progress_pct === undefined) newPct = 100;
    else if (payload.status === 'todo' && payload.progress_pct === undefined) newPct = 0;
    else if (payload.status === 'in_progress' && payload.progress_pct === undefined && newPct === 0) newPct = 40;
    else if (payload.status === 'in_review' && payload.progress_pct === undefined && newPct < 85) newPct = 85;

    if (payload.progress_pct !== undefined && payload.status === undefined) {
      if (newPct === 100) newStatus = 'done';
      else if (newPct === 0) newStatus = 'todo';
      else if (newPct >= 85) newStatus = 'in_review';
      else newStatus = 'in_progress';
    }

    await writeSection('project_tasks', {
      [safeFbKey(task.code)]: {
        code: task.code,
        status: newStatus,
        progress_pct: newPct,
        updated_at: utcNow(),
      },
    });
    return { ok: true };
  },

  submitTaskLink: async (taskId, payload) => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const tasks = getMergedTasks(store);
    const task = tasks.find((t) => t.id === taskId);
    if (!task) throw new Error('Task not found');

    const now = utcNow();
    const suid = newSyncUid();
    await writeSection('task_submissions', {
      [suid]: {
        sync_uid: suid,
        task_code: task.code,
        user_email: me.email,
        link_url: payload.link_url.trim(),
        link_type: payload.link_type || 'github',
        note: (payload.note || '').trim(),
        review_status: 'pending',
        instructor_comment: '',
        created_at: now,
        reviewed_at: '',
      },
    });

    if (task.status === 'todo') {
      await writeSection('project_tasks', {
        [safeFbKey(task.code)]: {
          code: task.code,
          status: 'in_review',
          progress_pct: Math.max(task.progress_pct, 80),
          updated_at: now,
        },
      });
    }
    return { ok: true };
  },

  reviewSubmission: async (submissionId, payload) => {
    const me = getCurrentUserFromToken();
    if (me?.role !== 'instructor') throw new Error('الاعتماد متاح لم. أسماء إبراهيم فقط');
    const store = await fetchStore();
    const sub = (store.task_submissions || {})[submissionId];
    if (!sub) throw new Error('Submission not found');

    const now = utcNow();
    await writeSection('task_submissions', {
      [submissionId]: {
        ...sub,
        review_status: payload.review_status,
        instructor_comment: (payload.instructor_comment || '').trim(),
        reviewed_at: now,
      },
    });

    if (payload.review_status === 'approved') {
      await writeSection('project_tasks', {
        [safeFbKey(sub.task_code)]: {
          code: sub.task_code,
          status: 'done',
          progress_pct: 100,
          updated_at: now,
        },
      });
    } else if (payload.review_status === 'needs_revision') {
      const curTask = (store.project_tasks || {})[safeFbKey(sub.task_code)] || {};
      await writeSection('project_tasks', {
        [safeFbKey(sub.task_code)]: {
          code: sub.task_code,
          status: 'in_progress',
          progress_pct: Math.min(Number(curTask.progress_pct || 70), 70),
          updated_at: now,
        },
      });
    }
    return { ok: true };
  },

  memberDetail: async (memberId) => {
    const store = await fetchStore();
    const member = SEED_USERS.find((u) => u.id === Number(memberId));
    if (!member) throw new Error('Member not found');

    const roadmap_summary = computeMemberRoadmapStats(store, member);
    const module_breakdown = SEED_MODULES.map((mod) => {
      const modTopics = SEED_TOPICS.filter((t) => t.module_id === mod.id);
      let completed_topics = 0;
      let links_count = 0;
      for (const tp of modTopics) {
        const rec = (store.topic_progress || {})[safeFbKey(`${member.email}__${tp.topic_key}`)] || {};
        if (rec.status === 'completed') completed_topics++;
        if ((rec.submission_link || '').trim()) links_count++;
      }
      return {
        ...mod,
        total_topics: modTopics.length,
        completed_topics,
        links_count,
        progress_pct: modTopics.length ? Math.round((completed_topics / modTopics.length) * 100) : 0,
      };
    });

    const topic_submissions = [];
    for (const tp of SEED_TOPICS) {
      const rec = (store.topic_progress || {})[safeFbKey(`${member.email}__${tp.topic_key}`)];
      if (rec && (rec.submission_link || '').trim()) {
        const mod = SEED_MODULES.find((m) => m.id === tp.module_id);
        topic_submissions.push({
          ...rec,
          id: `${member.id}-${tp.id}`,
          topic_title: tp.title,
          module_code: mod?.module_code || '',
          module_title_ar: mod?.title_ar || '',
        });
      }
    }

    const tasks = getMergedTasks(store);
    const task_submissions = Object.values(store.task_submissions || {})
      .filter((s) => s.user_email?.toLowerCase() === member.email.toLowerCase())
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
      .map((s, idx) => {
        const t = tasks.find((tk) => tk.code === s.task_code);
        return { ...s, id: s.sync_uid || `ms-${idx}`, task_title_ar: t?.title_ar || s.task_code };
      });

    return {
      member: sanitizeUser(member),
      roadmap_summary,
      module_breakdown,
      topic_submissions,
      assigned_tasks: tasks.map((t) => ({ ...t, stage_number: t.stage_id })),
      task_submissions,
    };
  },

  createComment: async (payload) => {
    const me = getCurrentUserFromToken();
    const now = utcNow();
    const suid = newSyncUid();

    let target_key = '';
    if (payload.target_type === 'task') {
      const t = SEED_TASKS.find((tk) => tk.id === payload.target_id);
      target_key = t?.code || '';
    } else {
      const tp = SEED_TOPICS.find((t) => t.id === payload.target_id);
      target_key = tp?.topic_key || '';
    }
    const subj = payload.subject_user_id ? SEED_USERS.find((u) => u.id === payload.subject_user_id) : null;

    await writeSection('comments', {
      [suid]: {
        sync_uid: suid,
        target_type: payload.target_type,
        target_key,
        subject_email: subj?.email || null,
        author_email: me.email,
        body: payload.body.trim(),
        created_at: now,
      },
    });
    return { id: suid, ok: true };
  },

  messageThreads: async () => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const msgs = Object.values(store.direct_messages || {});

    const peers = SEED_USERS.filter((u) => u.id !== me.id).sort((a, b) => {
      const rank = (r) => (r === 'instructor' ? 0 : r === 'lead' ? 1 : 2);
      return rank(a.role) - rank(b.role) || a.id - b.id;
    });

    const threads = peers.map((p) => {
      const conv = msgs
        .filter(
          (m) =>
            (m.sender_email?.toLowerCase() === me.email.toLowerCase() &&
              m.recipient_email?.toLowerCase() === p.email.toLowerCase()) ||
            (m.sender_email?.toLowerCase() === p.email.toLowerCase() &&
              m.recipient_email?.toLowerCase() === me.email.toLowerCase())
        )
        .sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''));

      const unread_count = conv.filter(
        (m) => m.recipient_email?.toLowerCase() === me.email.toLowerCase() && !m.is_read
      ).length;

      return {
        peer: sanitizeUser(p),
        unread_count,
        last_message: conv.length ? conv[conv.length - 1] : null,
      };
    });

    return { threads };
  },

  conversation: async (peerId) => {
    const me = getCurrentUserFromToken();
    const store = await fetchStore();
    const peer = SEED_USERS.find((u) => u.id === Number(peerId));
    if (!peer) throw new Error('Peer not found');

    const msgs = Object.values(store.direct_messages || {});
    const conv = msgs
      .filter(
        (m) =>
          (m.sender_email?.toLowerCase() === me.email.toLowerCase() &&
            m.recipient_email?.toLowerCase() === peer.email.toLowerCase()) ||
          (m.sender_email?.toLowerCase() === peer.email.toLowerCase() &&
            m.recipient_email?.toLowerCase() === me.email.toLowerCase())
      )
      .sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''));

    // Mark incoming messages as read
    const toMarkRead = {};
    for (const m of conv) {
      if (m.recipient_email?.toLowerCase() === me.email.toLowerCase() && !m.is_read && m.sync_uid) {
        toMarkRead[m.sync_uid] = { ...m, is_read: 1 };
      }
    }
    if (Object.keys(toMarkRead).length > 0) {
      await writeSection('direct_messages', toMarkRead);
    }

    return {
      peer: sanitizeUser(peer),
      messages: conv.map((m, idx) => {
        const su = userByEmail(m.sender_email);
        return {
          ...m,
          id: m.sync_uid || `dm-${idx}`,
          sender_id: su?.id || 0,
          sender_name: su?.name || m.sender_email,
          sender_arabic_name: su?.arabic_name || m.sender_email,
        };
      }),
    };
  },

  sendMessage: async (peerId, body) => {
    const me = getCurrentUserFromToken();
    const peer = SEED_USERS.find((u) => u.id === Number(peerId));
    if (!peer) throw new Error('Recipient not found');

    const now = utcNow();
    const suid = newSyncUid();
    await writeSection('direct_messages', {
      [suid]: {
        sync_uid: suid,
        sender_email: me.email,
        recipient_email: peer.email,
        body: body.trim(),
        is_read: 0,
        created_at: now,
      },
    });
    return { id: suid, ok: true };
  },

  announcements: async () => {
    const store = await fetchStore();
    const list = Object.values(store.announcements || {})
      .sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
      .map((a, idx) => {
        const au = userByEmail(a.author_email);
        return {
          ...a,
          id: a.sync_uid || `ann-${idx}`,
          author_name: au?.name || a.author_email,
          author_arabic_name: au?.arabic_name || a.author_email,
        };
      });
    return { announcements: list };
  },

  createAnnouncement: async (payload) => {
    const me = getCurrentUserFromToken();
    if (me?.role !== 'instructor' && me?.role !== 'lead') {
      throw new Error('نشر التنبيهات متاح للمشرفة أو قائد الفريق فقط');
    }
    const now = utcNow();
    const suid = newSyncUid();
    await writeSection('announcements', {
      [suid]: {
        sync_uid: suid,
        author_email: me.email,
        title: payload.title.trim(),
        body: payload.body.trim(),
        priority: payload.priority || 'normal',
        created_at: now,
      },
    });
    return { id: suid, ok: true };
  },
};
