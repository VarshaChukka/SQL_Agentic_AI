import { parseWorkspaceError } from '../api/errors';
import remarkGfm from 'remark-gfm';
import {usePreferences} from '../store/preferences';
import Phrase from './Phrase';
import { Bot, CheckCircle2, Circle, AlertCircle, Copy, Clock } from 'lucide-react';
import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import clsx from 'clsx';

const TOOL_LABELS = {
  verify_equivalence: { label: 'Verifying equivalent results', color: 'text-green-400' },
  get_schema:          { label: 'Reading schema',   color: 'text-blue-400'   },
  run_query:           { label: 'Executing query',  color: 'text-green-400'  },
  run_explain_analyze: { label: 'Analysing plan',   color: 'text-purple-400' },
  get_indexes:         { label: 'Checking indexes', color: 'text-yellow-400' },
  check_query_safety:  { label: 'Safety check',     color: 'text-orange-400' },
};



export function CopyButton({ text, label }) {
  const {t}=usePreferences();
  const [status, setStatus] = useState('');
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setStatus('Copied');
    } catch { setStatus('Copy failed'); }
    setTimeout(() => setStatus(''), 2000);
  };
  return <button onClick={copy} className="btn-ghost p-1" title={t(label)} aria-label={t(label)}>
    {status ? <span role="status">{t(status)}</span> : <Copy size={12} />}
  </button>;
}

function CopyableCode({ children }) {
  const text = String(children ?? '');
  return (
    <div className="relative group">
      <span className="absolute top-1 right-1"><CopyButton text={text} label="Copy SQL" /></span>
      <code className="block bg-[#0B0F14] p-3 pr-8 rounded-lg text-xs font-mono
                       text-green-300 overflow-x-auto whitespace-pre">
        {text}
      </code>
    </div>
  );
}

function StepItem({ step,index }) {
  const meta = TOOL_LABELS[step.tool] || { label: step.tool, color: 'text-gray-400' };
  return (
    <details className="step-item fade-in"><summary><small>{index+1}</small>
      <span className={clsx('flex-shrink-0', meta.color)}>
        {step.status === 'running'
          ? <Circle size={12} className="animate-pulse" />
          : step.status === 'completed' ? <CheckCircle2 size={12} /> : <AlertCircle size={12} />
        }
      </span>
      <span className={meta.color}><Phrase>{meta.label}</Phrase> ({step.status})</span></summary>
      {step.input && <pre>{JSON.stringify(step.input,null,2)}</pre>}
      {Number.isFinite(step.duration_ms) && <small>{step.duration_ms} ms</small>}
    </details>
  );
}

function MarkdownReport({ content }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]}
      components={{
          img({ alt }) { return alt || null; },
        code({ children, className }) {
          const isBlock = className?.includes('language-');
          return isBlock
            ? <CopyableCode>{children}</CopyableCode>
            : <code className="bg-surface px-1 py-0.5 rounded text-xs font-mono text-accent">{children}</code>;
        },
        pre({ children }) {
          return <pre className="my-2">{children}</pre>;
        },
        h2({ children }) {
          return <h2 className="text-sm font-bold text-white mt-4 mb-1.5">{children}</h2>;
        },
        p({ children }) {
          return <p className="text-xs text-gray-300 leading-relaxed mb-2">{children}</p>;
        },
        ul({ children }) {
          return <ul className="list-disc list-inside text-xs text-gray-300 mb-2 space-y-0.5">{children}</ul>;
        },
        li({ children }) {
          return <li className="text-xs text-gray-300">{children}</li>;
        },
        strong({ children }) {
          return <strong className="text-gray-100 font-semibold">{children}</strong>;
        },
      }}
    >
      {content}
    </ReactMarkdown>
  );
}

export default function AIPanel({ state }) {
  const { agentStatus, agentReport, agentSteps, agentError } = state;
  const parsedError = agentError ? parseWorkspaceError(agentError, 'Agent Error') : null;
  return (
    <div className="assistant flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-border flex-shrink-0">
        <div className="flex items-center gap-2">
          <Bot size={13} className="text-accent" />
          <span className="text-xs font-semibold text-gray-300 uppercase tracking-wider">
            <Phrase>AI Assistant</Phrase>
          </span>
          {agentStatus === 'loading' && (
            <span className="flex gap-0.5">
              <span className="thinking-dot w-1 h-1 bg-accent rounded-full" />
              <span className="thinking-dot w-1 h-1 bg-accent rounded-full" />
              <span className="thinking-dot w-1 h-1 bg-accent rounded-full" />
            </span>
          )}
        </div>
        {agentReport && (
          <CopyButton text={agentReport} label="Copy report" />
        )}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3">

        {/* Idle */}
        {agentStatus === 'idle' && (
          <div className="flex flex-col items-center justify-center h-full gap-3 text-center">
            <Bot size={28} className="text-gray-700" />
            <div>
              <p className="text-xs font-semibold text-gray-500 mb-1"><Phrase>AI Assistant</Phrase></p>
              <p className="text-xs text-gray-600 leading-relaxed">
                <Phrase>Run a query, debug SQL, or ask a natural language question. The agent will analyse and respond here.</Phrase>
              </p>
            </div>
          </div>
        )}

        {/* Loading steps */}
        {agentStatus === 'loading' && (
          <div className="bg-surface rounded-lg p-3 space-y-1 fade-in">
            <p className="text-xs font-semibold text-gray-400 mb-2 uppercase tracking-wider">
              Agent thinking…
            </p>
            {agentSteps.map((step, i) => <StepItem key={i} index={i} step={step} />)}
            {agentSteps.length === 0 && (
              <p className="text-xs text-gray-500 animate-pulse">Initialising…</p>
            )}
          </div>
        )}

        {/* Completed steps summary */}
        {agentStatus !== 'loading' && agentSteps.length > 0 && (
          <div className="bg-surface rounded-lg p-3 space-y-1 fade-in">
            <p className="text-xs font-semibold text-gray-400 mb-2 uppercase tracking-wider">
              Trace: {agentSteps.length} step{agentSteps.length !== 1 ? 's' : ''}
            </p>
            {agentSteps.map((step, i) => (
              <StepItem key={i} index={i} step={step} />
            ))}
          </div>
        )}

        {/* Full report */}
        {agentStatus === 'success' && agentReport && (
          <div className="prose prose-invert prose-xs max-w-none fade-in">
            <MarkdownReport content={agentReport} />
          </div>
        )}

        {/* Error */}
        {agentStatus === 'error' && parsedError && (
          <div className={clsx(
            'rounded-lg p-3 fade-in border',
            parsedError.isRateLimit
              ? 'bg-yellow-900/20 border-yellow-800/50'
              : 'bg-red-900/20 border-red-800/50'
          )}>
            <div className="flex items-center gap-2 mb-2">
              {parsedError.isRateLimit
                ? <Clock size={13} className="text-yellow-400" />
                : <AlertCircle size={13} className="text-red-400" />
              }
              <span className={clsx(
                'text-xs font-semibold',
                parsedError.isRateLimit ? 'text-yellow-400' : 'text-red-400'
              )}>
                {parsedError.title}
              </span>
            </div>
            <p className={clsx(
              'text-xs leading-relaxed',
              parsedError.isRateLimit ? 'text-yellow-300' : 'text-red-300'
            )}>
              {parsedError.message}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}