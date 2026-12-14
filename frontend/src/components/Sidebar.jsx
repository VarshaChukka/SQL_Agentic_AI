import {WorkspaceNav} from './WorkspaceNav';
import {Feather,Search} from 'lucide-react';
import Phrase from './Phrase';
import {usePreferences} from '../store/preferences';
import { useState, useEffect, useRef } from 'react';
import { X, Trash2, Pencil } from 'lucide-react';
import api, { errorMessage } from '../api/client';
import { dateGroup } from '../store/dateGroups';
import { ACTIONS } from '../store/useAppState';

function boundary(day, next = false) {
  if (!day) return undefined;
  const date = new Date(day + 'T00:00:00');
  if (next) date.setDate(date.getDate() + 1);
  return date.toISOString();
}

export default function Sidebar({ session,onAccount,onSettings,dispatch, chat, onChat, onClose }) {
  const {t,values}=usePreferences();
  const [kind, setKind] = useState('history');
  const [q, setQuery] = useState('');
  const [mode, setMode] = useState('');
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [pages, setPages] = useState(1);
  const [version, setVersion] = useState(0);
  const [items, setItems] = useState([]);
  const [more, setMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [checked, setChecked] = useState([]);
  const [action, setAction] = useState(null);
  const [title, setTitle] = useState('');
  const [saving, setSaving] = useState(false);
  const dialog = useRef(null);
  const restoreId = useRef(null);
  const queries = kind === 'history';
  const refresh = () => setVersion(v => v + 1);
  useEffect(() => {
    const event = queries ? 'history-changed' : 'threads-changed';
    window.addEventListener(event, refresh);
    return () => window.removeEventListener(event, refresh);
  }, [queries]);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setLoading(true); setError('');
      const rows = [];
      let next = true;
      try {
        for (let n = 0; n < pages && next; n++) {
          const params = { q, offset: n*30, limit:30 };
          if (queries) Object.assign(params,{mode,start:boundary(start),end:boundary(end,true)});
          const {data} = await api.get('/api/' + kind,{params,signal:controller.signal});
          rows.push(...data.items); next=data.more;
        }
        if (!controller.signal.aborted) {
          setItems([...new Map(rows.map(row => [row.id,row])).values()]);
          setMore(next);
        }
      } catch (err) {
        if (!controller.signal.aborted) setError(errorMessage(err));
      } finally { if (!controller.signal.aborted) setLoading(false); }
    }
    const timer = setTimeout(load,100);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [kind,q,mode,start,end,pages,version,queries]);

  function filter(setter,value) {
    setter(value); setPages(1); setChecked([]); setItems([]); setMore(false); setLoading(true);
  }
  async function select(row) {
    if (!queries) { onChat(); chat.open(row.id); onClose?.(); return; }
    const id = crypto.randomUUID();
    restoreId.current=id;
    dispatch({type:'RESTORE_START',id}); setError('');
    try {
      const {data} = await api.get('/api/history/'+row.id);
      if (restoreId.current===id) {
        dispatch({type:ACTIONS.LOAD_HISTORY_ITEM,id,payload:data}); onClose?.();
      }
    } catch (err) { if (restoreId.current===id) setError(errorMessage(err)); }
  }
  async function confirm(type,row) {
    if(type==='rename'){
      try{
        const {data}=await api.get('/api/conversations/'+row.id,{params:{limit:1}});
        row={...row,title:data.title,revision:data.revision};
      }catch(err){setError(errorMessage(err));return;}
    }
    if(!dialog.current || dialog.current.open)return;
    setAction({type,row}); setTitle(row?.title || ''); setError(''); dialog.current.showModal();
  }
  async function apply(event) {
    event.preventDefault(); setSaving(true); setError('');
    try {
      if (action.type==='rename') {
        await api.patch('/api/conversations/'+action.row.id,{title,revision:action.row.revision});
        if (chat.selected.current===action.row.id) await chat.open(action.row.id);
      } else if (!queries) {
        await api.delete('/api/conversations/'+action.row.id);
        if (chat.selected.current===action.row.id) chat.reset();
      } else if (action.row) await api.delete('/api/history/'+action.row.id);
      else await api.post('/api/history/delete',action.type==='all'?{all:true}:{ids:checked});
      setChecked([]); dialog.current.close();
    } catch (err) { setError(errorMessage(err)); dialog.current.close(); }
    finally { setSaving(false); refresh(); }
  }
  const prompt = action?.type==='rename'?'Rename conversation':action?.type==='all'?'Clear all query history?':
    queries?'Delete selected query history?':'Delete conversation and messages?';
  return <aside className="library flex flex-col h-full panel text-xs">
    <button className="new-thread" onClick={()=>{onChat();chat.newChat();onClose?.();}}><Feather size={16}/>{t('New chat')}</button>
    <div className="flex gap-1 items-center px-2 py-2 border-b border-border">
      {[['history','History'],['conversations','Conversations']].map(([key,label]) =>
        <button key={key} className={'btn-ghost '+(key===kind?'text-accent':'')} aria-pressed={key===kind}
          onClick={()=>{if (key!==kind) { filter(setKind,key);setQuery(''); }}}>{t(label)}</button>)}
      {onClose && <button className="btn-ghost ml-auto" aria-label="Close sidebar" onClick={onClose}><X size={14}/></button>}
    </div>
    <div className="p-2 space-y-2 border-b border-border">
      <div className="library-search"><Search size={14}/><input aria-label={'Search '+kind} placeholder={t(queries?'Search SQL or input':'Search conversations')}
        value={q} onChange={e=>filter(setQuery,e.target.value)} className="w-full bg-surface rounded p-2"/></div>
      {queries && <details><summary>{t('Filter by mode or date')}</summary>
        <select aria-label="History mode" value={mode} onChange={e=>filter(setMode,e.target.value)} className="bg-surface">
          {['','query','debug','optimize','explain','nl_to_sql','auto'].map(m=><option key={m} value={m}>{m || 'All modes'}</option>)}
        </select>
        {[['From',start,setStart],['Through',end,setEnd]].map(([label,value,setter])=>
          <label key={label} className="block">{label} <input type="date" value={value} className="bg-surface"
            onChange={e=>filter(setter,e.target.value)}/></label>)}</details>}
      <div className="flex gap-2">
        {queries ? <>
          {checked.length>0 && <button className="btn-ghost" onClick={()=>confirm('bulk')}>Delete selected ({checked.length})</button>}
          {items.length>0 && <button className="btn-ghost" title="Clear all history" onClick={()=>confirm('all')}>{t('Clear all')}</button>}
        </> : <button className="btn-ghost" onClick={()=>{onChat();chat.newChat();}}>{t('Start conversation')}</button>}
      </div>
    </div>
    {error && <p role="alert" className="p-2 text-red-300">{error} <button onClick={refresh}><Phrase>Reload</Phrase></button></p>}
    {loading && <p className="p-2" role="status">Loading…</p>}
    {!loading && !items.length && !error && <p className="p-3 text-gray-400">{t(q || (queries && (mode || start || end))?'No matching records.':queries?'No queries yet.':'No conversations yet.')}</p>}
    <div className="flex-1 overflow-auto">
      {items.map((row,i)=><div key={row.id}>
        {(!i || dateGroup(row.timestamp)!==dateGroup(items[i-1].timestamp)) &&
          <h3 className="px-2 py-1 text-gray-400">{t(dateGroup(row.timestamp))}</h3>}
        <div className="flex items-center gap-1 border-b border-border px-2 py-1">
          {queries && <input type="checkbox" aria-label={'Select '+row.preview} checked={checked.includes(row.id)}
            onChange={e=>setChecked(old=>e.target.checked?[...old,row.id]:old.filter(x=>x!==row.id))}/>}
          <button onClick={()=>select(row)} className="flex-1 min-w-0 text-left p-1">
            <span className="block truncate">{queries?row.preview || row.mode:row.title}</span>
            <small className="text-gray-400">{queries?row.mode+' · '+row.status+' · ':''}{new Date(row.timestamp).toLocaleString(values.locale)}</small>
          </button>
          {!queries && <button title="Rename conversation" onClick={()=>confirm('rename',row)}><Pencil size={13}/></button>}
          <button title={queries?'Delete query':'Delete conversation'} onClick={()=>confirm('one',row)}><Trash2 size={13}/></button>
        </div>
      </div>)}
      {more && <button disabled={loading} className="btn-ghost" onClick={()=>setPages(n=>n+1)}>{t('Load more')}</button>}
    </div>
    {!onClose && <WorkspaceNav {...{session,onAccount,onSettings}}/>}
    <dialog ref={dialog} aria-labelledby="library-action" className="m-auto bg-card text-gray-200 rounded p-5 backdrop:bg-black/60">
      <form onSubmit={apply}><h2 className="mb-3" id="library-action">{prompt}</h2>
        {action?.type==='rename' && <input aria-label="Conversation title" autoFocus required maxLength={120} value={title}
          onChange={e=>setTitle(e.target.value)} className="bg-surface p-2"/>}
        <button type="button" disabled={saving} className="btn-ghost" onClick={()=>dialog.current.close()}>{t('Cancel')}</button>
        <button disabled={saving} className="btn-ghost">{action?.type==='rename'?'Save title':action?.type==='all'?'Clear history':'Delete'}</button>
      </form>
    </dialog>
  </aside>;
}
