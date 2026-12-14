import {CopyButton} from './AIPanel';
import {AlignLeft} from 'lucide-react';
import Phrase from './Phrase';
import {usePreferences} from '../store/preferences';
import VoiceInput from './VoiceInput';
import { lazy, Suspense,useRef,useState } from 'react';
import { Play, Zap, Bug, Eye, RotateCcw } from 'lucide-react';
import { ACTIONS } from '../store/useAppState';
import { runQuery, runAgent, errorMessage } from '../api/client';

const Editor = lazy(() => import('./SqlEditor'));

const MODE_LABELS = {
  query:     { label: 'Run Query', icon: Play },
  auto:      { label: 'Auto', icon: Play },
  debug:     { label: 'Debug',     icon: Bug  },
  optimize:  { label: 'Optimize',  icon: Zap  },
  explain:   { label: 'Explain',   icon: Eye  },
  nl_to_sql: { label: 'Convert',   icon: Zap  },
};

export default function EditorPanel({ state, dispatch }) {
  const {light,t,values}=usePreferences();
  const editorRef=useRef(null);
  const submitting=useRef(false);
  const [formatError,setFormatError]=useState('');
  const { mode, sql, nlQuery, activeMode, queryStatus, agentStatus } = state;
  const isLoading = queryStatus === 'loading' || agentStatus === 'loading';
  const input = mode === 'nl' ? nlQuery : sql;

  const handleRun = async () => {
    if (submitting.current || isLoading || !input.trim()) return;
    submitting.current=true;
    const id = crypto.randomUUID();
    const snapshot = { mode, activeMode, sql, nlQuery, queryStatus: 'success',
      queryResult: null, queryError: null, executionPlan: null, planError: null,
      agentStatus: 'idle', agentReport: null, agentSteps: [], agentFinalSql: null, agentError: null };
    dispatch({ type: ACTIONS.START, id });
    try {
      if (activeMode === 'query') {
        const {analysis, plan, analysis_error, plan_error, ...result} = await runQuery(sql, id);
        Object.assign(snapshot, { originalSql:sql, queryResult: result, executionPlan: plan, agentReport: analysis,
          agentFinalSql: sql, agentStatus: analysis_error ? 'error' : 'success',
          agentError: analysis_error, planError: plan_error });
      } else {
        const result = await runAgent(mode === 'nl' ? nlQuery : activeMode, mode === 'sql' ? sql : null, activeMode,id);
        snapshot.agentSteps = result.steps || [];
        snapshot.agentReport = result.report;
        if (result.status === 'clarification_required') {
          Object.assign(snapshot, {queryStatus:'idle',agentStatus:'success',
            agentTermination:result.status,originalInput:input});
        } else if (result.status !== 'completed' || !result.final_sql || !result.query_result) {
          throw new Error(result.report || 'Final SQL verification failed.');
        } else {
          Object.assign(snapshot, {originalSql:mode==='sql'?sql:null,originalInput:input,
            sql:result.final_sql,agentFinalSql:result.final_sql,queryResult:result.query_result,
            agentStatus:'success',executionPlan:result.execution_plan,planError:result.plan_error || null});
        }
      }
    } catch (error) {
      snapshot.queryStatus = 'error';
      snapshot.queryError = errorMessage(error);
      if (activeMode !== 'query') {
        snapshot.agentStatus = 'error';
        snapshot.agentError = snapshot.queryError;
      }
    }
    submitting.current=false;
    snapshot.status = snapshot.queryError || snapshot.agentError || snapshot.planError ? 'error' : 'success';
    window.dispatchEvent(new Event('history-changed'));
    dispatch({ type: ACTIONS.FINISH, id, payload: snapshot, timestamp: new Date().toISOString() });
  };

  const handleClear = () => {
    dispatch({ type: ACTIONS.SET_SQL,      payload: '' });
    dispatch({ type: ACTIONS.SET_NL_QUERY, payload: '' });
    dispatch({ type: ACTIONS.CLEAR_RESULTS });
  };

  async function formatSql(){
    const editor=editorRef.current, model=editor?.getModel(), original=model?.getValue();
    if(!original)return;
    try{
      const {format}=await import('sql-formatter');
      const formatted=format(original,{language:'postgresql',keywordCase:values.formatting==='uppercase'?'upper':values.formatting==='lowercase'?'lower':'preserve'});
      if(model.isDisposed() || model.getValue()!==original)return;
      editor.pushUndoStop();editor.executeEdits('format',[{range:model.getFullModelRange(),text:formatted}]);editor.pushUndoStop();setFormatError('');
    }catch{setFormatError('Formatting unavailable for this statement.');}
  }
  const ActionIcon  = MODE_LABELS[activeMode]?.icon  || Play;
  const actionLabel = MODE_LABELS[activeMode]?.label || 'Run';

  return (
    <div className="editor-panel flex flex-col h-full panel" onKeyDownCapture={e=>{
      if(mode==='sql'&&(e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();e.stopPropagation();handleRun();}
    }}>
      <div className="flex items-center justify-between px-3 py-2 border-b border-border flex-shrink-0">
        <span className="text-xs text-gray-500 font-mono uppercase tracking-wider">
          {t(mode === 'sql' ? 'SQL Editor' : 'Natural Language')}
        </span>
        <div className="flex items-center gap-2">
          {mode==='sql' && sql && <><button aria-label="Format SQL" title="Format SQL" className="btn-ghost" disabled={isLoading} onClick={formatSql}><AlignLeft size={15}/></button>
            <CopyButton text={sql} label="Copy editor SQL"/></>}
          <button onClick={handleClear} className="btn-ghost" title="Clear">
            <RotateCcw size={13} />
            <span className="hidden sm:inline"><Phrase>Clear</Phrase></span>
          </button>
          <button onClick={handleRun} disabled={isLoading || !input.trim()} className="btn-primary">
            {isLoading ? (
              <>
                <span className="flex gap-0.5">
                  <span className="thinking-dot w-1 h-1 bg-black rounded-full" />
                  <span className="thinking-dot w-1 h-1 bg-black rounded-full" />
                  <span className="thinking-dot w-1 h-1 bg-black rounded-full" />
                </span>
                <Phrase>Running...</Phrase>
              </>
            ) : (
              <><ActionIcon size={13} />{t(actionLabel)}</>
            )}
          </button>
        </div>
      </div>

      {formatError && <p role="alert">{formatError}</p>}
      {state.originalSql && state.originalSql !== sql && <details className="px-3 text-xs">
        <summary><Phrase>Original SQL</Phrase></summary><pre className="max-h-32 overflow-auto">{state.originalSql}</pre>
      </details>}
      {state.originalInput && state.originalInput !== state.originalSql && <details className="px-3 text-xs">
        <summary><Phrase>Original input</Phrase></summary><pre>{state.originalInput}</pre>
      </details>}
      {state.elapsedMs != null && <p className="px-3 text-xs">Saved request ({state.status}), {Math.round(state.elapsedMs)} ms</p>}
      {!state.executionPlan && state.planMetrics && Object.entries(state.planMetrics).map(([label,ms]) =>
        <p key={label} className="px-3 text-xs">{label} {ms} ms</p>)}
      {state.storageNotes?.map(note => <p key={note} className="px-3 text-xs text-yellow-300">{note}</p>)}
      <div className="flex-1 overflow-hidden">
        {mode === 'sql' ? (
          <Suspense fallback={<p className="p-3 text-gray-500"><Phrase>Loading SQL editor...</Phrase></p>}>
          <Editor
            height="100%"
            defaultLanguage="sql"
            value={sql}
            onChange={(val) => dispatch({ type: ACTIONS.SET_SQL, payload: val || '' })}
            onMount={editor=>{editorRef.current=editor;}}
            theme={light?"atelier-day":"atelier-night"}
            options={{
              placeholder:"Write a SQL query...", automaticLayout:true, readOnly: isLoading, lineHeight:23, fontSize: 14, fontFamily: "Consolas, monospace",
              minimap: { enabled: false }, lineNumbers: 'on',
              scrollBeyondLastLine: false, wordWrap: 'on', padding: { top: 12 },
              renderLineHighlight: 'line', cursorBlinking: 'smooth', smoothScrolling: true,
            }}
          />
          </Suspense>
        ) : (
          <div className="h-full p-4 flex flex-col gap-3">
            <VoiceInput disabled={isLoading} value={nlQuery} onText={text=>dispatch({type:ACTIONS.SET_NL_QUERY,payload:text})}/>
            <textarea
              readOnly={isLoading}
              value={nlQuery}
              onChange={(e) => dispatch({ type: ACTIONS.SET_NL_QUERY, payload: e.target.value })}
              placeholder={`Ask anything about your database in plain English...\n\nExamples:\n• Show me all users who signed up in the last 7 days\n• Find the top 5 customers by total spending\n• Show completed orders from USA sorted by amount`}
              className="flex-1 w-full bg-transparent text-gray-200 text-sm font-sans
                         placeholder-gray-600 resize-none outline-none leading-relaxed"
              onKeyDown={(e) => { if (e.key === 'Enter' && e.ctrlKey) handleRun(); }}
            />
            <p className="text-xs text-gray-600">
              Press <kbd className="px-1 py-0.5 bg-surface rounded text-gray-400">Ctrl+Enter</kbd> to run
            </p>
          </div>
        )}
      </div>
      <div className="editor-foot"><span>PostgreSQL</span><span>{isLoading?t('Running...'):(queryStatus==='success'?t('Completed'):queryStatus==='error'?t('Error'):'')}</span><kbd>Ctrl + Enter</kbd></div>
    </div>
  );
}
