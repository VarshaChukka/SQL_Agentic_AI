import {Bell,Settings2,UserRound} from 'lucide-react';
import {usePreferences} from '../store/preferences';
export function WorkspaceNav({session,onAccount,onSettings}){
  const {t,notes=[]}=usePreferences(), count=notes.filter(n=>!n.seen).length;
  return <nav className="workspace-nav" aria-label={t('Account')}>
    <button title={t('Settings')} aria-label={t('Settings')} onClick={()=>onSettings('General')}><Settings2 size={16}/><span>{t('Settings')}</span></button>
    {!session.guest && <button aria-label={t('Notifications')} title={t('Notifications')} onClick={()=>onSettings('Notifications')}><Bell size={16}/><span>{t('Notifications')}</span>{count>0&&<small>{count}</small>}</button>}
    <button className="nav-account" title={t(session.guest?'Guest account':'Account')} aria-label={t(session.guest?'Guest account':'Account')} onClick={onAccount}>
      <span className="avatar">{session.name?session.name.charAt(0):<UserRound size={15}/>}</span><span>{session.name||t('Guest account')}</span></button>
  </nav>;
}
