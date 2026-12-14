import {Brand,WelcomeArt} from './Identity';
import {ArrowRight,ArrowUpRight} from 'lucide-react';
import PublicAppearance from './PublicAppearance';
import Phrase from './Phrase';
import PreferenceProvider from './PreferenceProvider';

import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
const App = lazy(() => import('../App'));
const Settings = lazy(() => import('./Settings'));
import api, { bindSession, errorMessage } from '../api/client';

const root = '/api/auth/';
const titles = { settings:'Settings', alerts:'Notifications', transfer: 'Keep guest history?', login: 'Sign in', register: 'Create account', forgot: 'Recover password',
  verify: 'Verify identity', profile: 'Your account', name: 'Update name', password: 'Change password',
  identity: 'Change verified contact', delete: 'Delete account', sessions: 'Active sessions' };

function Field({ label, name, password, type = 'text', ...props }) {
  const [visible, setVisible] = useState(false);
  return <div className="mb-3">
    <label className="block text-sm mb-1" htmlFor={name}><Phrase>{label}</Phrase></label>
    <div className="flex gap-2">
      <input id={name} name={name} required type={password && !visible ? 'password' : type}
        className="min-w-0 flex-1 rounded border border-border bg-surface px-3 py-2 text-sm" {...props} />
      {password && <button className="btn-ghost" type="button" aria-label={(visible ? 'Hide ' : 'Show ') + label}
        onClick={() => setVisible(!visible)}>{visible ? 'Hide' : 'Show'}</button>}
    </div>
  </div>;
}

let googleScript;
function GoogleButton({ complete, remember, busy, onError }) {
  const container = useRef(null);
  const handler = useRef(null);
  useEffect(() => { handler.current = credential => complete(credential, remember); }, [complete, remember]);
  useEffect(() => {
    let cancelled = false;
    async function init() {
      const { data } = await api.get(root + 'options');
      if (!data.google_client_id || cancelled) return;
      googleScript ??= new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = 'https://accounts.google.com/gsi/client';
        script.async = true;
        script.onload = resolve;
        script.onerror = () => { googleScript = null; reject(new Error('Google sign-in could not load.')); };
        document.head.appendChild(script);
      });
      await googleScript;
      if (cancelled) return;
      const reply = await api.post(root + 'google/nonce');
      if (cancelled) return;
      window.google.accounts.id.initialize({ client_id: data.google_client_id, nonce: reply.data.nonce,
        callback: value => { if (!cancelled) handler.current(value.credential); } });
      window.google.accounts.id.renderButton(container.current, { theme: 'filled_black', size: 'large' });
    }
    init().catch(err => { if (!cancelled) onError(errorMessage(err)); });
    return () => { cancelled = true; };
  }, [onError]);
  return <div inert={busy || undefined} className="mt-3" ref={container} />;
}

export default function Access() {
  const [session, setSession] = useState(null);
  const [page, setPage] = useState('loading');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [challenge, setChallenge] = useState(null);
  const [googleAttempt, setGoogleAttempt] = useState(0);
  const [remember, setRemember] = useState(false);
  const [devices, setDevices] = useState([]);
  const channel = useRef(null);
  const lastId = useRef(null);

  const setIdentity = useCallback(value => {
    if (lastId.current && lastId.current !== value?.session_id) {
      try { sessionStorage.removeItem('sqlagent-history-' + lastId.current); } catch { /* Storage disabled */ }
    }
    lastId.current = value?.session_id;
    bindSession(value?.session_id);
    setSession(value);
    setPage(value?.pending_guest ? 'transfer' : value ? 'workspace' : 'login');
    setChallenge(null);
  }, []);
  const restore = useCallback(async () => {
    const { data } = await api.get(root + 'me');
    setIdentity(data);
  }, [setIdentity]);
  useEffect(() => {
    const ended = () => setIdentity(null);
    const check = () => restore().catch(err => {
      if (err.response?.status !== 401) setError(errorMessage(err));
      ended();
    });
    check();
    channel.current = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel('sqlagent-session');
    if (channel.current) channel.current.onmessage = check;
    window.addEventListener('workspace-session-ended', ended);
    window.addEventListener('workspace-account-changed', check);
    return () => {
      channel.current?.close();
      window.removeEventListener('workspace-session-ended', ended);
      window.removeEventListener('workspace-account-changed', check);
    };
  }, [setIdentity, restore]);

  function go(next) { setError(''); setNotice(''); setPage(next); }
  async function action(fn) {
    if (busy) return;
    setBusy(true); setError(''); setNotice('');
    try { await fn(); } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }
  async function signedIn() {
    // The new identity supersedes the previous guest or member session.
    bindSession(null);
    await restore();
    channel.current?.postMessage('changed');
  }
  function signedOut(message) {
    setIdentity(null); setNotice(message); channel.current?.postMessage('changed');
  }
  async function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    await action(async () => {
      if (page === 'login') {
        await api.post(root + 'login', { ...data, remember });
        await signedIn();
      } else if (['register','forgot','identity','delete'].includes(page)) {
        const reply = await api.post(root + page, data);
        setChallenge({ id:reply.data.challenge, purpose:page });
        setPage('verify'); setNotice(reply.data.message);
      } else if (page === 'verify') {
        const reply = await api.post(root + 'verify', { ...data, challenge:challenge.id });
        if (['delete','forgot'].includes(challenge.purpose)) signedOut(reply.data.message);
        else await signedIn();
      } else if (page === 'name') {
        await api.patch(root + 'profile', data);
        await restore(); go('profile'); setNotice('Name updated.');
      } else if (page === 'password') {
        const reply = await api.post(root + 'password', data);
        signedOut(reply.data.message);
      }
    });
  }
  const logOut = all => action(async () => {
    await api.post(root + (all ? 'logout-all' : 'logout')); signedOut('Signed out.');
  });
  const showSessions = () => action(async () => {
    setDevices((await api.get(root + 'sessions')).data); go('sessions');
  });
  const nav = (label, next) => <button type="button" disabled={busy} className="btn-ghost" onClick={() => go(next)}><Phrase>{label}</Phrase></button>;
  const pass = (name, label, isNew=false) => <Field name={name} label={label} password maxLength={128}
    minLength={isNew ? 12 : 1} autoComplete={isNew ? 'new-password' : 'current-password'} />;
  if(page==='loading')return <div role="status" aria-label="Restoring session"/>;
  const settingsPage=['settings','alerts'].includes(page);
  const entry=!session || ['register','login','forgot','verify'].includes(page);
  const account = page === 'profile';
  return <PreferenceProvider key={session?.session_id || "anonymous"} session={session} workspaceActive={page==='workspace'}>
    {session && page !== 'transfer' && <div className={page === 'workspace' ? 'h-full' : 'hidden'}>
      <Suspense fallback={<p role="status"><Phrase>Loading...</Phrase></p>}><App key={session.session_id} session={session} onSettings={section=>go(section==='Notifications'?'alerts':'settings')} onAccount={() => go('profile')} /></Suspense>
    </div>}
    {page !== 'workspace' && <main className={'access '+(entry?'entry':settingsPage?'preferences-page':'account-page')}>
      <header className="identity-bar"><Brand/>{!session?<PublicAppearance/>:<button className="btn-ghost" onClick={()=>go('workspace')}><Phrase>Return to workspace</Phrase><ArrowUpRight size={16}/></button>}</header>
      <div className="access-body">{entry && <WelcomeArt/>}
      <section className="access-content">
        <h1 className="page-title"><Phrase>{titles[page] || 'Restoring session…'}</Phrase></h1>
        {error && <p role="alert" className="text-red-300 text-sm mb-3">{error}</p>}
        {notice && <p role="status" className="text-sm mb-3">{notice}</p>}
        {['settings','alerts'].includes(page) && session ? <Suspense fallback={<p role="status"><Phrase>Loading...</Phrase></p>}><Settings session={session} go={go} showSessions={showSessions} logOut={logOut} initial={page==='alerts'?'Notifications':'General'}/></Suspense> : page === 'transfer' ? <>
          <p className="text-sm mb-3"><Phrase>Keep the queries and conversations from this guest session in your account?</Phrase></p>
          {[['Transfer history',true],['Discard guest history',false]].map(([label,accept]) =>
            <button key={label} disabled={busy} className="btn-ghost" onClick={() => action(async () => {
              await api.post('/api/history/transfer',{accept}); await restore();
              window.dispatchEvent(new Event('history-changed')); window.dispatchEvent(new Event('threads-changed'));
            })}>{label}</button>)}
        </> : account ? <>
          <div className="account-initial">{(session?.name || "G").slice(0,1)}</div><p className="profile-name">{session?.guest ? 'Guest session' : session?.name}</p>
          <p className="mb-4 text-sm text-gray-400">{session?.guest ? 'Temporary workspace. Sign in to manage your account.' :
            Object.values(session?.contacts || {}).join(' · ') || 'Verify a contact for account recovery.'}</p>
          <div className="flex flex-wrap gap-2">
            {nav('Settings','settings')}
            {session?.guest ? <>{nav('Sign in','login')}{nav('Create account','register')}</> : <>
              {nav('Update name','name')}{nav('Change verified contact','identity')}{nav('Change password','password')}
              <button disabled={busy} className="btn-ghost" onClick={showSessions}><Phrase>Active sessions</Phrase></button>
              {nav('Delete account','delete')}
              <button disabled={busy} className="btn-ghost" onClick={() => logOut(true)}><Phrase>Sign out all devices</Phrase></button>
            </>}
            <button disabled={busy} className="btn-ghost" onClick={() => logOut(false)}><Phrase>Sign out</Phrase></button>
          </div>
        </> : page === 'sessions' ? <>
          <ul>{devices.map(s => <li key={s.id} className="border-b border-border py-2 text-sm">
            {s.current ? 'Current session' : 'Session'} · {new Date(s.created_at).toLocaleString(document.documentElement.lang)}<p>{s.client_info || "Browser information unavailable"}</p><p>Last active: {s.last_active ? new Date(s.last_active).toLocaleString(document.documentElement.lang) : "Unavailable"}</p>
            <button disabled={busy} className="btn-ghost" onClick={() => action(async () => {
              await api.delete(root + 'sessions/' + s.id);
              if (s.current) signedOut('Session revoked.');
              else setDevices(items => items.filter(item => item.id !== s.id));
            })}><Phrase>Revoke</Phrase></button></li>)}</ul><button className="btn-ghost" onClick={()=>action(async()=>{await api.post(root+'sessions/revoke-others');setDevices(items=>items.filter(s=>s.current));})}><Phrase>Sign out other sessions</Phrase></button>{nav('Back','profile')}
        </> : page !== 'loading' && <>
          <form key={page} onSubmit={submit}>
            {['register','name'].includes(page) && <Field label="Full name" name="name" autoComplete="name" maxLength={120}
              defaultValue={page === 'name' ? session?.name : ''} />}
            {['login','register','forgot','identity','delete'].includes(page) && <Field
              label={page === 'identity' ? 'New email or international phone' : 'Email or international phone'} name="identity"
              autoComplete="username" maxLength={320} />}
            {page === 'login' && pass('password','Password')}
            {page === 'register' && pass('password','Password (12 or more characters)',true)}
            {page === 'register' && pass('confirmation','Confirm password',true)}
            {page === 'login' && <label className="block text-sm mb-3"><input type="checkbox" checked={remember}
              onChange={e => setRemember(e.target.checked)} /> <Phrase>Remember me</Phrase></label>}
            {page === 'verify' && <Field label="Verification code" name="code" inputMode="numeric" pattern="[0-9]{6}"
              maxLength={6} autoComplete="one-time-code" />}
            {page === 'password' && pass('current','Current password')}
            {page === 'identity' && <Field name="current" label="Current password (leave blank for Google sign-in)"
              password required={false} autoComplete="current-password" />}
            {(page === 'password' || (page === 'verify' && challenge?.purpose === 'forgot')) &&
              <>{pass('password','New password',true)}{pass('confirmation','Confirm password',true)}</>}
            {page === 'delete' && <Field name="confirmation" label="Type DELETE to permanently delete your account"
              pattern="DELETE" autoComplete="off" />}
            <button disabled={busy} className="btn-primary submit" type="submit"><Phrase>{busy ? 'Please wait…' :
              page === 'verify' ? 'Verify code' : titles[page]}</Phrase><ArrowRight size={16}/></button>
          </form>
          <div className="form-links">
            {page === 'login' && <>{nav('Create account','register')}{nav('Forgot password','forgot')}</>}
            {page === 'verify' && <button disabled={busy} className="btn-ghost" onClick={() => action(async () => {
              setNotice((await api.post(root + 'resend',{ challenge:challenge.id })).data.message);
            })}><Phrase>Resend code</Phrase></button>}
            {page !== 'login' && nav('Back', session ? 'profile' : 'login')}
            
          </div>
          {page === 'login' && <>
            <GoogleButton key={googleAttempt} complete={(credential, persist) => action(async () => {
              try { await api.post(root + 'google',{ credential, remember:persist }); await signedIn(); }
              catch (err) { setGoogleAttempt(n => n + 1); throw err; }
            })} remember={remember} busy={busy} onError={setError} />
            {!session && <div className="guest-entry">
              <button disabled={busy} className="btn-ghost" onClick={() => action(async () => {
                await api.post(root + 'guest'); await signedIn();
              })}><Phrase>Continue as Guest</Phrase><ArrowUpRight size={15}/></button>
              <p className="text-xs text-gray-400 mt-1"><Phrase>Temporary access for two hours. Guest history expires with the session. Sign in to choose whether to keep it.</Phrase></p>
            </div>}
          </>}
        </>}
      </section></div>
    </main>}
  </PreferenceProvider>;
}
