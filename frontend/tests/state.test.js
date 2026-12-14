import test from 'node:test';
import assert from 'node:assert/strict';
import { reducer } from '../src/store/useAppState.js';

test('restore wins over a delayed response and resets absent legacy fields', () => {
  const old = { history: [], executionPlan: [{ old: true }], queryResult: { rows: [] } };
  const pending = reducer(old, { type: 'START', id: 'pending' });
  assert.equal(pending.executionPlan, null);
  assert.equal(pending.queryResult, null);
  const item = { mode: 'nl', sql: 'SELECT 1', nlQuery: 'one', agentReport: 'answer' };
  const restored = reducer(pending, { type: 'LOAD_HISTORY_ITEM', payload: item });
  assert.equal(restored.activeMode, 'nl_to_sql');
  assert.equal(restored.agentStatus, 'success');
  for (const type of ['UPDATE', 'FINISH']) {
    assert.equal(reducer(restored, { type, id: 'pending', payload: old }), restored);
  }
});

test('restore keeps partial successes and distinct errors', () => {
  const value = { queryStatus: 'success', queryResult: { rows: [] }, planError: 'plan failed',
    agentStatus: 'error', agentError: 'analysis failed', status: 'error' };
  const state = reducer({ history: [] }, { type: 'LOAD_HISTORY_ITEM', payload: value });
  for (const [key, data] of Object.entries(value)) assert.deepEqual(state[key], data);
  assert.equal(state.queryError, null);
});

import {dateGroup} from '../src/store/dateGroups.js';

test('history groups use local calendar boundaries', () => {
  const now = new Date(2026, 11, 12, 1);
  for (const [days, group] of [[0,'Today'],[1,'Yesterday'],[7,'Previous 7 Days'],[8,'Previous 30 Days'],[30,'Previous 30 Days'],[31,'Older']]) {
    assert.equal(dateGroup(new Date(2026,11,12-days,0),now),group);
  }
});

test('late restore cannot replace a newer execution', () => {
  const restore = reducer({}, {type:'RESTORE_START',id:'restore'});
  const running = reducer(restore,{type:'START',id:'run'});
  assert.equal(reducer(running,{type:'LOAD_HISTORY_ITEM',id:'restore',payload:{}}),running);
});
