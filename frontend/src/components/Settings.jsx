import Phrase from './Phrase';
import {useEffect,useRef,useState} from 'react';
import api,{errorMessage} from '../api/client';
import {usePreferences} from '../store/preferences';

const sections=['General','Appearance','Profile','Account','Devices and sessions','Language','AI preferences','Voice input',
  'Notifications','Privacy and data controls','History management','Workspace preferences'];
const languages={en:'English',hi:'हिन्दी',te:'తెలుగు'};
export default function Settings({session,go,showSessions,logOut,initial='General'}){
  const {record,values,save,reload,notes,refreshNotes,t}=usePreferences();
  const [section,setSection]=useState(initial);
  const [busy,setBusy]=useState(false);
  const [feedback,setFeedback]=useState('');
  const [avatar,setAvatar]=useState('');
  const [version,setVersion]=useState(0);
  const [pending,setPending]=useState(null);
  const confirm=useRef(null);
  useEffect(()=>{
    if(!record?.has_avatar || session.guest)return;
    let active=true,url;
    api.get('/api/settings/avatar',{responseType:'blob'}).then(({data})=>{
      if(active){url=URL.createObjectURL(data);setAvatar(url);}
    }).catch(()=>{});
    return ()=>{active=false;if(url)URL.revokeObjectURL(url);};
  },[record?.has_avatar,session.guest,version]);
  async function act(fn){
    setFeedback('');setBusy(true);
    try{await fn();setFeedback('Saved');}catch(err){setFeedback(errorMessage(err));}finally{setBusy(false);}
  }
  const button=(label,fn)=><button type="button" disabled={busy} className="btn-ghost" onClick={fn}>{t(label)}</button>;
  const select=(key,label,options)=><label className="block py-2">{t(label)} <select aria-label={t(label)} className="bg-surface p-1" disabled={busy}
    value={values[key]} onChange={e=>{
      const value=key.endsWith('_days')?Number(e.target.value):e.target.value;
      const apply=()=>save({[key]:value});
      if(key.endsWith('_days') && value<values[key])ask('Older records will expire and be permanently deleted. Apply shorter retention?',apply);
      else act(apply);
    }}>
    {options.map(v=><option key={v} value={v}>{languages[v]||t(v)}</option>)}</select></label>;
  const toggle=(key,label)=><label className="flex items-center gap-2 py-2"><input type="checkbox" checked={values[key]} disabled={busy}
    onChange={e=>{const enabled=e.target.checked;act(async()=>{
      if(enabled && key==='browser_alerts' && (!('Notification' in window) || await Notification.requestPermission()!=='granted'))
        throw new Error('Browser notifications unavailable. In-app notifications remain available.');
      await save({[key]:enabled});
    });}}/>{t(label)}</label>;
  function ask(label,fn){setPending({label,fn});confirm.current.showModal();}
  function clear(scope){
    ask('Permanently delete '+scope+'? This cannot be undone.',async()=>{
      await api.delete('/api/settings/activity/'+scope);
      window.dispatchEvent(new CustomEvent('activity-cleared',{detail:scope}));
      for(const event of ['history-changed','threads-changed'])window.dispatchEvent(new Event(event));
      await refreshNotes();
    });
  }
  async function download(){
    const {data}=await api.get('/api/settings/export',{responseType:'blob'});
    const url=URL.createObjectURL(data);const link=document.createElement('a');
    link.href=url;link.download='sqlagent-data.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  const memberOnly=<p><Phrase>Sign in with an account to manage private account data.</Phrase></p>;
  return <div className="settings-layout"><nav className="settings-nav" aria-label={t("Settings")}>{sections.map(s=><button key={s} data-section={s} aria-current={s===section?"page":undefined} onClick={()=>{setSection(s);setFeedback('');}}>{t(s)}</button>)}</nav><div className="settings-body">
    <label className="settings-picker">{t('Settings')} <select aria-label="Settings section" className="bg-surface p-2" value={section}
      onChange={e=>{setSection(e.target.value);setFeedback('');}}>
      {sections.map(s=><option key={s} value={s}>{t(s)}</option>)}</select></label>
    <h2 className="font-semibold">{t(section)}</h2>
    {section==='General' && <>{button('Reset settings',()=>ask('Restore default preferences? Saved history will be kept.',()=>save({},true)))}</>}
    {section==='Appearance' && select('theme','Theme',['system','light','dark'])}
    {section==='Language' && <>{select('locale','Interface language',Object.keys(languages))}{select('language','Response language',['auto',...Object.keys(languages)])}</>}
    {section==='AI preferences' && <>{select('language','Response language',['auto',...Object.keys(languages)])}
      {select('detail','Explanation detail',['concise','balanced','detailed'])}{select('expertise','Technical level',['beginner','intermediate','advanced'])}
      {select('formatting','SQL keyword style',['preserve','uppercase','lowercase'])}</>}
    {section==='Voice input' && toggle('voice','Enable microphone controls')}
    {section==='Profile' && (session.guest?memberOnly:<>
      {record?.has_avatar && avatar?<img src={avatar} className="w-16 h-16 rounded-full" alt="Profile"/>:
        <span className="font-semibold">{session.name?.trim().split(/\s+/).slice(0,2).map(n=>n[0]).join('').toUpperCase()}</span>}
      <p>{session.name}</p><label>Profile picture (PNG, JPEG or WebP, 2 MiB maximum)
      <input type="file" disabled={busy} accept="image/png,image/jpeg,image/webp" onChange={e=>{
        const file=e.target.files[0];if(file)act(async()=>{await api.put('/api/settings/avatar',file,{headers:{'Content-Type':file.type}});
          await reload();setVersion(v=>v+1);});}}/></label>
      {record?.has_avatar && button('Remove picture',()=>act(async()=>{await api.delete('/api/settings/avatar');await reload();setAvatar('');}))}
      {button('Update name',()=>go('name'))}
      {Object.entries(session.contacts||{}).map(([kind,v])=><p key={kind}>{kind} ({t("verified")}) · {v}</p>)}
      <p>Google · {t(session.google_connected?'Connected':'Not connected')}</p>{button('Change verified contact',()=>go('identity'))}</>)}
    {section==='Account' && <>{!session.guest && <>{button('Change password',()=>go('password'))}{button('Delete account',()=>go('delete'))}
      {button('Sign out all devices',()=>logOut(true))}</>}{button('Sign out',()=>logOut(false))}</>}
    {section==='Devices and sessions' && (session.guest?memberOnly:button('Active sessions',showSessions))}
    {section==='Notifications' && <>{toggle('security_events','Security events')}{toggle('completion_events','Completion events')}
      {toggle('browser_alerts','Browser notifications')}{!session.guest && toggle('email_alerts','Email security notifications')}
      {values.browser_alerts && 'Notification' in window && Notification.permission!=='granted' &&
        button('Allow on this browser',()=>act(async()=>{if(await Notification.requestPermission()!=='granted')
          throw new Error('Browser notifications unavailable. Use the notification center.');}))}
      {button('Mark all as read',()=>act(async()=>{await api.post('/api/settings/notifications/read');await refreshNotes();}))}
      {notes.length===0 && <p>{t('No notifications.')}</p>}
      {notes.map(n=><div key={n.id} className="border-t border-border py-2"><strong>{t(n.kind.replaceAll('_',' '))}</strong>
        <small> · {new Date(n.created_at).toLocaleString(values.locale)}</small>
        {!n.seen && button('Mark as read',()=>act(async()=>{await api.post('/api/settings/notifications/read?id='+n.id);await refreshNotes();}))}
        {button('Delete',()=>act(async()=>{await api.delete('/api/settings/notifications/'+n.id);await refreshNotes();}))}</div>)}</>}
    {['Privacy and data controls','History management'].includes(section) && <>
      {toggle('store_queries','Store query history')}{toggle('store_chats','Store chat history')}
      <p>{t('Disabling storage applies to future submissions. Existing records stay available until deleted or expired.')}</p>
      {section==='History management' && <>
        <p>Expired records are removed automatically. Server maximum: {record?.max_days} days.</p>
        {record?.limits && <p>{t('Storage limits')}: {record.limits.query_limit} {t('queries')}, {record.limits.thread_limit} {t('conversations')},
          {' '}{record.limits.message_limit} {t('messages per conversation')}, {record.limits.rows} {t('rows per result')},
          {' '}{record.limits.field_bytes.toLocaleString(values.locale)} {t('bytes per field')}.</p>}
        {['query_days','chat_days'].map((key,i)=><div key={key}>{select(key,i?'Conversation retention days':'Query retention days',
          [...new Set([1,7,30,90,record?.max_days,values[key]].filter(n=>n && n<=record?.max_days))].sort((a,b)=>a-b).map(String))}</div>)}</>}
      {!session.guest && <>{select('guest_transfer','Guest transfer',['ask','discard'])}
        <p>{t('Discard permanently drops guest activity when signing in. Ask lets you decide each time.')}</p>
        {button('Delete query history',()=>clear('queries'))}{button('Delete conversation history',()=>clear('chats'))}
        {button('Clear all stored activity',()=>clear('all'))}{button('Export personal data',()=>act(download))}
        {button('Delete account',()=>go('delete'))}</>}</>}
    {section==='Workspace preferences' && button('Reset layout',()=>{window.dispatchEvent(new Event('reset-layout'));setFeedback('Layout restored.');})}
    {feedback && <p role="status">{t(feedback)}</p>}
    <dialog ref={confirm} className="m-auto bg-card text-gray-200 p-5 rounded"><p>{t(pending?.label)}</p>
      {button('Cancel',()=>confirm.current.close())}{button('Confirm',()=>{confirm.current.close();act(pending.fn);})}</dialog>
  </div></div>;
}
