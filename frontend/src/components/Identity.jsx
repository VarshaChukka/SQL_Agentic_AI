import {Asterisk,Sunrise,Sun,Sunset,Moon} from 'lucide-react';
import {useEffect,useState} from 'react';
import {usePreferences} from '../store/preferences';

export function Brand(){
  return <span className="brand"><span className="brand-mark"><Asterisk aria-hidden size={27}/></span>SQL Atelier</span>;
}
const periods=[
  ['Good night','शुभ रात्रि','శుభ రాత్రి',Moon],
  ['Good morning','सुप्रभात','శుభోదయం',Sunrise],
  ['Good afternoon','शुभ दोपहर','శుభ మధ్యాహ్నం',Sun],
  ['Good evening','शुभ संध्या','శుభ సాయంత్రం',Sunset],
];
export function Greeting({name,compact=false}){
  const {values}=usePreferences();
  const [now,setNow]=useState(()=>new Date());
  useEffect(()=>{const timer=setInterval(()=>setNow(new Date()),60000);return()=>clearInterval(timer);},[]);
  const h=now.getHours();
  const entry=periods[h<5||h>=22?0:h<12?1:h<17?2:3];
  const Icon=entry[3], words=entry[{hi:1,te:2}[values.locale]||0];
  if(compact)return <span className="personal-greeting">{words}{name?', '+name:''}.</span>;
  return <div className="greeting"><time dateTime={now.toISOString()}><Icon size={17} aria-hidden/>
    {new Intl.DateTimeFormat(values.locale,{weekday:'long',month:'long',day:'numeric'}).format(now)}</time>
    <h2>{words}<i>.</i></h2></div>;
}

export function WelcomeArt(){
  const [intro]=useState(()=>{try{return !sessionStorage.getItem('atelier-introduced');}catch{return false;}});
  useEffect(()=>{try{sessionStorage.setItem('atelier-introduced','1');}catch{/* Optional. */}},[]);
  return <div className={'welcome-art '+(intro?'introduce':'')}>
    <Greeting/><img src="/art/meridian.webp" className="meridian" alt="" fetchPriority="high"/>
  </div>;
}
