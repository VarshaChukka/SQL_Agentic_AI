import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
  timeout: 120_000,
});

// ── Query endpoints ───────────────────────────────────────────────────────────
export const runQuery     = (sql)         => api.post('/api/query/run',     { sql }).then(r => r.data);
export const explainQuery = (sql)         => api.post('/api/query/explain', { sql }).then(r => r.data);
export const getSchema    = (table = '')  => api.get('/api/query/schema', { params: { table } }).then(r => r.data);
export const analyzeQuery = (sql)         => api.post('/api/query/analyze', { sql }).then(r => r.data);

// ── Agent endpoints ───────────────────────────────────────────────────────────
export const runAgent = (message, sql = null, mode = 'auto') =>
  api.post('/api/agent/run', { message, sql, mode }).then(r => r.data);

// ── Chat endpoint (conversational, no tools) ──────────────────────────────────
export const sendChatMessage = (message, history = [], contextSql = null) =>
  api.post('/api/chat/send', {
    message,
    history,
    context_sql: contextSql,
  }).then(r => r.data);

export default api;