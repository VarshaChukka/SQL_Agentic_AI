import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  withCredentials: true,
  headers: { 'Content-Type': 'application/json', 'X-Workspace-Request': '1' },
  timeout: 120_000,
});

let refreshPending;
let sessionId;
export function bindSession(id) { sessionId = id; }

async function renew() {
  try {
    return (await api.get('/api/auth/me', { skipRefresh: true })).data;
  } catch (error) {
    if (error.response?.status !== 401) throw error;
    return (await api.post('/api/auth/refresh', {}, { skipRefresh: true })).data;
  }
}

api.interceptors.request.use(config => {
  config.workspaceSession ??= sessionId;
  return config;
});

api.interceptors.response.use(undefined, async error => {
  const config = error.config;
  if (error.response?.status !== 401 || !config || config.skipRefresh ||
      ['/api/auth/login', '/api/auth/google', '/api/auth/google/nonce'].includes(config.url)) throw error;
  config.skipRefresh = true;
  try {
    refreshPending ??= (navigator.locks ? navigator.locks.request('sqlagent-refresh', renew) : renew())
      .finally(() => { refreshPending = null; });
    const session = await refreshPending;
    if (config.workspaceSession && config.workspaceSession !== session.session_id) {
      window.dispatchEvent(new Event('workspace-account-changed'));
      throw error;
    }
  } catch (failure) {
    if (failure.response?.status === 401) window.dispatchEvent(new Event('workspace-session-ended'));
    throw failure;
  }
  return api.request(config);
});

// ── Query endpoints ───────────────────────────────────────────────────────────
export const runQuery     = (sql, id) => api.post('/api/query/run', { sql, full: true }, {headers:{'Idempotency-Key':id}}).then(r => r.data);
export const explainQuery = (sql)         => api.post('/api/query/explain', { sql }).then(r => r.data);
export const getSchema    = (table = '')  => api.get('/api/query/schema', { params: { table } }).then(r => r.data);
export const analyzeQuery = (sql)         => api.post('/api/query/analyze', { sql }).then(r => r.data);

// ── Agent endpoints ───────────────────────────────────────────────────────────
export const runAgent = (message, sql = null, mode = 'auto', id) =>
  api.post('/api/agent/run', { message, sql, mode }, {headers:{'Idempotency-Key':id}}).then(r => r.data);

// ── Chat endpoint (conversational, no tools) ──────────────────────────────────
export const sendChatMessage = data => api.post('/api/chat/send', data).then(r => r.data);

export default api;
export function errorMessage(error) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(item => item.msg).join(', ');
  return detail?.message || detail?.reason || error?.message || 'Request failed.';
}
