import {memo} from 'react';
import { parseWorkspaceError } from '../api/errors';
import Phrase from './Phrase';
import {usePreferences} from '../store/preferences';
import { Table2, GitBranch, AlertCircle, Loader2, Clock } from 'lucide-react';
import { ACTIONS } from '../store/useAppState';
import clsx from 'clsx';



const ResultsTable = memo(function ResultsTable({ result }) {
  const {values}=usePreferences();
  if (!result?.rows) return null;
  const { rows, columns, row_count, truncated, total_count } = result;
  const numeric=new Set(columns.filter(col=>rows.some(r=>r[col]!=null) && rows.every(r=>r[col]==null || typeof r[col]==="number")));
  if (rows.length === 0) {
    return <div className="flex items-center justify-center h-full"><p className="text-xs text-gray-500">{total_count > 0 ? `No rows retained from ${total_count} result rows.` : 'Query returned 0 rows.'}</p></div>;
  }
  return (
    <div className="h-full flex flex-col">
      <div className="px-3 py-1.5 border-b border-border flex-shrink-0 flex items-center gap-3">
        <span className="text-xs text-gray-500">
          {row_count.toLocaleString(values.locale)} row{row_count !== 1 ? 's' : ''}
          {truncated && <span className="ml-1 text-yellow-500">(showing {row_count} of {total_count})</span>}
        </span>
      </div>
      <div className="flex-1 overflow-auto">
        <table aria-label="Query results" className="w-full text-xs font-mono border-collapse">
          <thead className="sticky top-0 bg-surface z-10">
            <tr>{columns.map((col) => <th key={col} style={{textAlign:numeric.has(col)?"right":"left"}} scope="col" className="px-3 py-2 text-left text-gray-400 font-semibold border-b border-border uppercase tracking-wider whitespace-nowrap">{col}</th>)}</tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-b border-border/30 hover:bg-surface/50 transition-colors">
                {columns.map((col) => (
                  <td key={col} className={clsx('px-3 py-1.5 text-gray-300 whitespace-nowrap max-w-xs truncate',typeof row[col]==='number' && 'numeric')} title={String(row[col] ?? '')}>
                    {row[col] === null ? <span className="text-gray-600 italic">null</span>
                      : typeof row[col] === 'boolean' ? <span className={row[col] ? 'text-green-400' : 'text-red-400'}>{String(row[col])}</span>
                      : typeof row[col] === 'number' ? <span className="text-blue-300">{row[col]}</span>
                      : typeof row[col]==='object'?JSON.stringify(row[col]):String(row[col])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
});

function PlanNode({node,depth=0,highest=false}){
  if(!node)return null;
  const children=node.Plans||[];
  const max=Math.max(...children.map(n=>n['Total Cost']??0));
  const fields=['Relation Name','Index Name','Join Type','Plan Rows','Actual Rows','Actual Loops','Startup Cost','Total Cost','Actual Startup Time','Actual Total Time','Index Cond','Filter'];
  return <details open={depth<2} className="plan-node">
    <summary><strong>{node['Node Type']}</strong>{node['Relation Name'] && <code>{node['Relation Name']}</code>}
      {highest && <small>Highest sibling cost estimate</small>}</summary>
    <dl>{fields.filter(key=>node[key]!=null).map(key=><div key={key}><dt>{key}</dt><dd>{String(node[key])}{key.endsWith('Time')?' ms':''}</dd></div>)}</dl>
    {children.map((child,i)=><PlanNode key={i} node={child} depth={depth+1} highest={children.length>1&&max>0&&child['Total Cost']===max}/>)}
  </details>;
}

function ExecutionPlan({ plan }) {
  let planData = null;
  if (Array.isArray(plan) && plan.length > 0) planData = plan[0];
  else if (plan && typeof plan === 'object' && plan['Plan']) planData = plan;

  if (!planData) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-2 px-4 text-center">
        <GitBranch size={24} className="text-gray-700" />
        <p className="text-xs text-gray-500"><Phrase>No execution plan yet.</Phrase></p>
        <p className="text-xs text-gray-600">Run a query in <span className="text-accent font-semibold">Query</span> mode with SQL to see the plan.</p>
      </div>
    );
  }

  const execTime = typeof planData['Execution Time'] === 'number' ? planData['Execution Time'].toFixed(2) : null;
  const planTime = typeof planData['Planning Time']  === 'number' ? planData['Planning Time'].toFixed(2)  : null;

  return (
    <div className="h-full flex flex-col">
      <div className="px-3 py-1.5 border-b border-border flex-shrink-0 flex items-center gap-4 flex-wrap">
        {execTime && <span className="text-xs text-gray-500">Execution: <span className="text-white font-mono">{execTime}ms</span></span>}
        {planTime && <span className="text-xs text-gray-500">Planning: <span className="text-white font-mono">{planTime}ms</span></span>}

      </div>
      <div className="flex-1 overflow-auto p-3">
        {planData['Plan'] ? <PlanNode node={planData['Plan']} /> : <p className="text-xs text-gray-500"><Phrase>Plan data unavailable.</Phrase></p>}
      </div>
    </div>
  );
}

export default function BottomPanel({ state, dispatch }) {
  const {t}=usePreferences();
  const { queryStatus, queryResult, queryError, executionPlan, activeResultTab } = state;
  const parsedError = queryError ? parseWorkspaceError(queryError) : null;

  return (
    <div className="flex flex-col h-full panel">
      <div className="flex items-center border-b border-border flex-shrink-0 px-2">
        <button onClick={() => dispatch({ type: ACTIONS.SET_RESULT_TAB, payload: 'results' })} className={clsx('tab', activeResultTab === 'results' && 'tab-active')}>
          <span className="flex items-center gap-1.5"><Table2 size={12} /> {t('Results')}</span>
        </button>
        <button onClick={() => dispatch({ type: ACTIONS.SET_RESULT_TAB, payload: 'plan' })} className={clsx('tab', activeResultTab === 'plan' && 'tab-active')}>
          <span className="flex items-center gap-1.5"><GitBranch size={12} /> {t('Execution Plan')}</span>
        </button>
      </div>

      <div className="flex-1 overflow-hidden">
        {queryStatus === 'loading' && (
          <div className="flex items-center justify-center h-full gap-2">
            <Loader2 size={14} className="animate-spin text-accent" />
            <span className="text-xs text-gray-400"><Phrase>Running...</Phrase></span>
          </div>
        )}
        {queryStatus === 'error' && parsedError && (
          <div className="p-4 fade-in">
            <div className={clsx('rounded-lg p-3 border', parsedError.isRateLimit ? 'bg-yellow-900/20 border-yellow-800/50' : 'bg-red-900/20 border-red-800/50')}>
              <div className="flex items-center gap-2 mb-2">
                {parsedError.isRateLimit ? <Clock size={13} className="text-yellow-400" /> : <AlertCircle size={13} className="text-red-400" />}
                <span className={clsx('text-xs font-semibold', parsedError.isRateLimit ? 'text-yellow-400' : 'text-red-400')}>{parsedError.title}</span>
              </div>
              <p className={clsx('text-xs leading-relaxed font-mono', parsedError.isRateLimit ? 'text-yellow-300' : 'text-red-300')}>{parsedError.message}</p>
            </div>
          </div>
        )}
        {queryStatus === 'idle' && activeResultTab === 'results' && (
          <div className="flex items-center justify-center h-full">
            <p className="text-xs text-gray-600">{t('Run a query to see results here.')}</p>
          </div>
        )}
        {queryStatus === 'success' && activeResultTab === 'results' && (
          <div className="h-full fade-in">
            {queryResult ? <ResultsTable result={queryResult} /> : (
              <div className="flex items-center justify-center h-full">
                <p className="text-xs text-gray-500">Agent completed. See AI panel for the full report.</p>
              </div>
            )}
          </div>
        )}
        {activeResultTab === 'plan' && !['loading', 'error'].includes(queryStatus) && <div className="h-full fade-in">{state.planError ? <p role="alert" className="p-3 text-red-300">{state.planError}</p> : <ExecutionPlan plan={executionPlan} />}</div>}
      </div>
    </div>
  );
}
