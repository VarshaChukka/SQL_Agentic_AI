export function parseWorkspaceError(raw, fallback = 'Error') {
  if (/429|rate[_ ]limit/i.test(raw)) {
    return {title:'Rate limit reached',message:raw,isRateLimit:true};
  }
  if (/ECONNREFUSED|Network Error/.test(raw)) {
    return {title:'Backend Offline',message:'Cannot reach the backend.',isRateLimit:false};
  }
  if (raw.startsWith('PostgreSQL error:')) {
    return {title:'SQL Error',message:raw.slice('PostgreSQL error:'.length).trim(),isRateLimit:false};
  }
  return {title:fallback,message:raw,isRateLimit:false};
}
