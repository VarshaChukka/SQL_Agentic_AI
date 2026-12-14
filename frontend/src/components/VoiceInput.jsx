import {useEffect,useRef,useState} from 'react';
import {usePreferences} from '../store/preferences';

export default function VoiceInput(props) {
  const {values,workspaceActive}=usePreferences();
  return values.voice && workspaceActive && !props.disabled
    ? <Recorder key={values.language+values.locale} {...props}/> : null;
}

function Recorder({value,onText,disabled=false}) {
  const {values,t}=usePreferences();
  const active=useRef(null);
  const [listening,setListening]=useState(false);
  const [message,setMessage]=useState('');
  const [draft,setDraft]=useState('');
  const Recognition=window.SpeechRecognition || window.webkitSpeechRecognition;
  useEffect(()=>()=>{const r=active.current; active.current=null; r?.abort();},[]);
  useEffect(()=>{
    const hide=()=>{if(document.hidden)cancel();};
    document.addEventListener('visibilitychange',hide);
    return ()=>document.removeEventListener('visibilitychange',hide);
  },[]);
  function start(){
    const r=new Recognition();
    const initial=value.trimEnd();
    let transcript='';
    active.current=r; r.interimResults=true;
    const lang=values.language==='auto'?values.locale:values.language;
    r.lang={hi:'hi-IN',te:'te-IN',en:'en-US'}[lang];
    r.onresult=e=>{
      if(active.current!==r)return;
      transcript=Array.from(e.results,entry=>entry[0].transcript).join(' ');
      setDraft(transcript);
    };
    r.onerror=e=>{
      if(active.current!==r)return;
      transcript=''; setMessage(e.error==='not-allowed'?'Microphone permission denied. Type or retry.':'Recognition failed. Type or retry.');
    };
    r.onend=()=>{
      if(active.current!==r)return;
      active.current=null;setListening(false);setDraft('');
      if(transcript)onText([initial,transcript.trim()].filter(Boolean).join(' '));
    };
    try {setMessage('');setDraft('');r.start();setListening(true);}
    catch {active.current=null;setMessage('Microphone unavailable. Type or retry.');}
  }
  function cancel(){const r=active.current;active.current=null;r?.abort();setListening(false);setDraft('');}
  return <div className="px-2 text-xs" aria-live="polite">
    {Recognition?<><span>{t('Your browser may use its speech service. Starting allows microphone transcription.')}</span>
      <button type="button" disabled={disabled} className="btn-ghost" onClick={()=>listening?active.current?.stop():start()}>
        {t(listening?'Stop listening':'Start listening')}</button>
      {listening && <><span>{t('Listening')} {draft}</span><button onClick={cancel}>{t('Cancel')}</button></>}</>
      :<span>{t('This browser lacks speech recognition. Use the text field.')}</span>}
    {message && <span role="status">{message}</span>}
  </div>;
}
