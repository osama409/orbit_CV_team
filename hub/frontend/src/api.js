const TOKEN_KEY = 'orbit_hub_token';

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function setStoredToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(path, { ...options, headers });
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    if (res.status === 401 && path !== '/api/auth/login') {
      setStoredToken('');
    }
    throw new Error(data?.detail || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  demoAccounts: () => request('/api/demo-accounts'),
  login: (email, password) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),
  me: () => request('/api/auth/me'),
  setOrgMode: (mode) =>
    request('/api/settings/org-mode', {
      method: 'PATCH',
      body: JSON.stringify({ mode }),
    }),
  dashboard: () => request('/api/dashboard'),
  parallelMatrix: () => request('/api/parallel-matrix'),
  roadmap: (memberId) =>
    request(memberId ? `/api/roadmap?member_id=${memberId}` : '/api/roadmap'),
  updateTopicProgress: (topicId, payload) =>
    request(`/api/roadmap/topic/${topicId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  reviewTopic: (payload) =>
    request('/api/roadmap/review', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  project: (mode) =>
    request(mode ? `/api/project?mode=${mode}` : '/api/project'),
  updateTaskProgress: (taskId, payload) =>
    request(`/api/project/tasks/${taskId}/progress`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  reassignTask: (taskId, payload) =>
    request(`/api/project/tasks/${taskId}/assign`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  submitTaskLink: (taskId, payload) =>
    request(`/api/project/tasks/${taskId}/submit-link`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reviewSubmission: (submissionId, payload) =>
    request(`/api/project/submissions/${submissionId}/review`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  memberDetail: (memberId) => request(`/api/team/members/${memberId}`),
  createComment: (payload) =>
    request('/api/comments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  messageThreads: () => request('/api/messages/threads'),
  conversation: (peerId) => request(`/api/messages/${peerId}`),
  sendMessage: (peerId, body) =>
    request(`/api/messages/${peerId}`, {
      method: 'POST',
      body: JSON.stringify({ body }),
    }),
  announcements: () => request('/api/announcements'),
  createAnnouncement: (payload) =>
    request('/api/announcements', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  firebaseStatus: () => request('/api/firebase/status'),
  firebaseSaveConfig: (database_url, auto_sync = true) =>
    request('/api/firebase/config', {
      method: 'POST',
      body: JSON.stringify({ database_url, auto_sync }),
    }),
  firebaseSyncNow: () =>
    request('/api/firebase/sync', {
      method: 'POST',
    }),
};
