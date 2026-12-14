import {useCallback,useEffect,useLayoutEffect,useRef,useState} from 'react';
import api from '../api/client';
import {defaults,PreferencesContext} from '../store/preferences';
import {translate} from '../store/translations';

export default function PreferenceProvider({session,children,workspaceActive}) {
  const [record,setRecord] = useState(()=>{
    if(session)return null;
    try{
      const theme=localStorage.getItem('sqlagent-public-theme'),locale=localStorage.getItem('sqlagent-public-locale');
      return {values:{theme:['light','dark'].includes(theme)?theme:'system',locale:['hi','te'].includes(locale)?locale:'en'}};
    }catch{return null;}
  });
  function setPublic(key,value){
    if(session)return;
    setRecord(old=>({values:{...old?.values,[key]:value}}));
    try{localStorage.setItem('sqlagent-public-'+key,value);}catch{/* Optional device storage. */}
  }
  const [notes,setNotes] = useState([]);
  const [systemLight,setSystemLight] = useState(()=>matchMedia('(prefers-color-scheme: light)').matches);
  const last = useRef(null);
  const reload = useCallback(async () => {
    const {data} = await api.get('/api/settings');
    setRecord(data);
  },[]);
  useEffect(()=>{
    if (!session) return;
    let active=true;
    api.get('/api/settings').then(({data})=>{if(active)setRecord(data);}).catch(()=>{if(active)setRecord({});});
    return ()=>{active=false;};
  },[session]);
  const values={...defaults,...record?.values};
  const light=values.theme==='light' || (values.theme==='system' && systemLight);
  useEffect(()=>{
    const media=matchMedia('(prefers-color-scheme: light)');
    const change=()=>setSystemLight(media.matches);
    media.addEventListener('change',change);
    return ()=>media.removeEventListener('change',change);
  },[]);
  useLayoutEffect(()=>{
    const root=document.documentElement;
    if(session && !record)return;
    root.style.colorScheme=light?"light":"dark"; root.dataset.theme=light?'light':'dark'; root.lang=values.locale;
    try {
      if(session && record) sessionStorage.setItem('workspace-appearance',values.theme);
      if(!session) sessionStorage.removeItem('workspace-appearance');
    } catch { /* Storage may be unavailable. */ }
  },[session,record,light,values.locale,values.theme]);
  const refreshNotes=useCallback(async ()=>{
    const {data}=await api.get('/api/settings/notifications');
    if(!Array.isArray(data)) return;
    if(last.current!==null && values.browser_alerts && 'Notification' in window && Notification.permission==='granted'){
      const latest=data.find(n=>n.id>last.current && !n.seen);
      if(latest){try{new Notification('SQL Agent',{body:translate(values.locale,latest.kind.replaceAll('_',' ')),tag:'sqlagent-'+latest.id});}catch{/* In-app delivery is still available. */}}
    }
    last.current=Math.max(last.current||0,data[0]?.id||0);
    setNotes(data);
  },[values.browser_alerts,values.locale]);
  useEffect(()=>{
    if(!session) return;
    const load=()=>refreshNotes().catch(()=>{});
    load(); const timer=setInterval(load,60000);
    window.addEventListener('history-changed',load);
    return ()=>{clearInterval(timer);window.removeEventListener('history-changed',load);};
  },[session,refreshNotes]);
  async function save(changes,reset=false){
    if(record?.revision==null) {await reload(); throw new Error('Settings reloaded. Please retry.');}
    try {
      const {data}=await api.patch('/api/settings',{changes,reset,revision:record.revision});
      setRecord(data);
      if(record.values?.store_chats!==data.values.store_chats)window.dispatchEvent(new Event('chat-policy-changed'));
    } catch(err){if(err.response?.status===409) await reload(); throw err;}
  }
  return <PreferencesContext.Provider value={{values,light,workspaceActive,setPublic,save,record,reload,notes,refreshNotes,t:key=>translate(values.locale,key)}}>
    {session && !record ? <p role="status">Loading workspace preferences...</p> : children}
  </PreferencesContext.Provider>;
}
