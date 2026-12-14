import { useReducer } from 'react';

export const ACTIONS = Object.fromEntries([
  'SET_MODE', 'SET_SQL', 'SET_NL_QUERY', 'SET_ACTIVE_MODE', 'START', 'UPDATE',
  'FINISH', 'HISTORY_STORAGE', 'SET_RESULT_TAB', 'REMOVE_HISTORY', 'CLEAR_ALL_HISTORY',
  'LOAD_HISTORY_ITEM', 'CLEAR_RESULTS',
].map(key => [key, key]));

const emptyOutput = {
  queryStatus: 'idle', queryResult: null, queryError: null, executionPlan: null, planError: null,
  agentStatus: 'idle', agentReport: null, agentSteps: [], agentFinalSql: null, agentError: null,
  planMetrics: null, originalSql: null, originalInput: null, elapsedMs: null, storageNotes: [], requestId: null, activeResultTab: 'results',
};

const initialState = { ...emptyOutput, mode: 'sql', activeMode: 'query', sql: '', nlQuery: '', history: [] };

export function reducer(state, action) {
  const value = action.payload;
  switch (action.type) {
    case ACTIONS.SET_MODE:
      return { ...state, ...emptyOutput, mode: value,
        activeMode: value === 'nl' ? 'nl_to_sql' : state.activeMode === 'nl_to_sql' ? 'query' : state.activeMode };
    case ACTIONS.SET_ACTIVE_MODE:
      return { ...state, ...emptyOutput, activeMode: value, mode: value === 'nl_to_sql' ? 'nl' : 'sql' };
    case ACTIONS.SET_SQL: return { ...state, sql: value };
    case ACTIONS.SET_NL_QUERY: return { ...state, nlQuery: value };
    case ACTIONS.SET_RESULT_TAB: return { ...state, activeResultTab: value };
    case ACTIONS.START:
      return { ...state, ...emptyOutput, requestId: action.id, queryStatus: 'loading',
        agentStatus: state.activeMode === 'query' ? 'idle' : 'loading' };
    case ACTIONS.UPDATE:
      return action.id === state.requestId ? { ...state, ...value } : state;
    case ACTIONS.FINISH: {
      if (action.id !== state.requestId) return state;
      return { ...state, ...value, requestId: null };
    }
    case 'RESTORE_START': return { ...state, ...emptyOutput, requestId: action.id };
    case ACTIONS.LOAD_HISTORY_ITEM:
      if (action.id && action.id !== state.requestId) return state;
      return { ...state, ...emptyOutput, sql: '',
        ...value,
        mode: value.mode === 'nl' || value.activeMode === 'nl_to_sql' ? 'nl' : 'sql',
        activeMode: value.mode === 'nl' ? 'nl_to_sql' : value.activeMode || 'query',
        nlQuery: value.nlQuery || '',
        queryStatus: value.queryStatus || (value.queryResult ? 'success' : value.status === 'error' ? 'error' : 'idle'),
        queryError: value.queryError || (value.status === 'error' && !value.queryStatus ? 'Query failed.' : null),
        agentStatus: value.agentStatus || (value.agentReport ? 'success' : 'idle'),
        requestId: null };
    case ACTIONS.CLEAR_RESULTS: return { ...state, ...emptyOutput };
    default: return state;
  }
}

export function useAppState() {
  const [state, dispatch] = useReducer(reducer, initialState);
  return { state, dispatch };
}
