import MobileLibrary from './components/MobileLibrary';
import {Greeting} from './components/Identity';
import { useRef, useState, useEffect } from 'react';
import { PanelGroup, Panel, PanelResizeHandle } from 'react-resizable-panels';
import { useAppState } from './store/useAppState';
import { useChat } from './store/useChat';
import {readLayout,remember,visiblePanel} from './store/layout';
import {usePreferences} from './store/preferences';
import Sidebar from './components/Sidebar';
import EditorPanel from './components/EditorPanel';
import AIPanel from './components/AIPanel';
import ChatPanel from './components/ChatPanel';
import BottomPanel from './components/BottomPanel';
import TopBar from './components/TopBar';

export default function App({ session, onAccount, onSettings }) {
  const { state, dispatch } = useAppState();
  const {values,t,record}=usePreferences();
  const chat = useChat(state,values.store_chats);
  const group=useRef(null), center=useRef(null), mobileGroup=useRef(null);
  const scope='sqlagent-layout-'+(record?.layout_id || session.session_id);
  const [sidebarOpen, setSidebarOpen]   = useState(() => window.innerWidth >= 768 && visiblePanel(scope+"-sidebar",true));
  const [aiPanelOpen, setAiPanelOpen] = useState(() => window.innerWidth < 768 || visiblePanel(scope+"-assistant",window.innerWidth>=1024));
  const [mobileLibrary,setMobileLibrary]=useState(false);
  const [rightTab, setRightTab] = useState('ai');
  const [isMobile, setIsMobile] = useState(() => window.innerWidth < 768);

  const vertical=readLayout(scope+'-vertical',2)||[60,40];
  const hKey=scope+'-horizontal-'+Number(sidebarOpen)+Number(aiPanelOpen);
  const horizontal=readLayout(hKey,1+Number(sidebarOpen)+Number(aiPanelOpen)) ||
    [...(sidebarOpen?[18]:[]),100-(sidebarOpen?18:0)-(aiPanelOpen?25:0),...(aiPanelOpen?[25]:[])];
  const mobileKey=scope+'-mobile-'+Number(aiPanelOpen);
  const mobileLayout=readLayout(mobileKey,aiPanelOpen?3:2)||(aiPanelOpen?[42,32,26]:[65,35]);
  const savedSize=useRef(readLayout(scope+'-before-expand',2));
  useEffect(()=>{
    if(!isMobile){
      remember(scope+'-sidebar',sidebarOpen);remember(scope+'-assistant',aiPanelOpen);
    }
  },[scope,isMobile,sidebarOpen,aiPanelOpen]);
  const [focus,setFocus]=useState(()=>vertical[0]===0?'results':vertical[1]===0?'editor':'');
  function focusPanel(which){
    if(!center.current)return;
    if(focus===which){
      center.current.setLayout(savedSize.current||[60,40]);setFocus('');
    }else{
      if(!focus){savedSize.current=center.current.getLayout();remember(scope+"-before-expand",savedSize.current);}
      center.current.setLayout(which==='editor'?[100,0]:[0,100]);setFocus(which);
    }
  }
  useEffect(()=>{
    const reset=()=>{remember(scope+'-mobile-1',[42,32,26]);remember(scope+'-mobile-0',[65,35]);for(const flags of ['00','01','10','11'])remember(scope+'-horizontal-'+flags,null);remember(scope+'-vertical',[60,40]);setFocus('');setSidebarOpen(window.innerWidth>=768);setAiPanelOpen(true);
      requestAnimationFrame(()=>{if(group.current?.getLayout().length===3)group.current.setLayout([18,57,25]);
        center.current?.setLayout([60,40]);if(mobileGroup.current?.getLayout().length===3)mobileGroup.current.setLayout([42,32,26]);});};
    window.addEventListener('reset-layout',reset);return ()=>window.removeEventListener('reset-layout',reset);
  },[scope]);
  useEffect(()=>{
    const clear=e=>{if(e.detail!=='queries')chat.reset();if(e.detail!=='chats')dispatch({type:'CLEAR_RESULTS'});};
    const resetChat=()=>chat.reset();
    window.addEventListener('chat-policy-changed',resetChat);
    window.addEventListener('activity-cleared',clear);return ()=>{window.removeEventListener('activity-cleared',clear);window.removeEventListener('chat-policy-changed',resetChat);};
  },[chat,dispatch]);
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 1024px)');
    const mobile = window.matchMedia('(max-width: 767px)');
    const resize = () => {
      setIsMobile(mobile.matches);
      setAiPanelOpen(desktop.matches || mobile.matches);
    };
    desktop.addEventListener('change', resize);
    mobile.addEventListener('change', resize);
    return () => {
      desktop.removeEventListener('change', resize);
      mobile.removeEventListener('change', resize);
    };
  }, []);

  const RightPanel = (
    <div className="flex flex-col h-full">
      {/* Tab switcher */}
      <div className="flex border-b border-border flex-shrink-0 bg-card">
        <button
          onClick={() => setRightTab('ai')}
          className={`flex-1 py-2 text-xs font-semibold transition-colors ${rightTab === 'ai' ? 'text-accent border-b-2 border-accent' : 'text-gray-500 hover:text-gray-300'}`}
        >
          {t('AI Report')}
        </button>
        <button
          onClick={() => setRightTab('chat')}
          className={`flex-1 py-2 text-xs font-semibold transition-colors ${rightTab === 'chat' ? 'text-accent border-b-2 border-accent' : 'text-gray-500 hover:text-gray-300'}`}
        >
          {t('Chat')}
        </button>
      </div>
      <div className="flex-1 overflow-hidden">
        {rightTab === 'ai'
          ? <AIPanel state={state} dispatch={dispatch} />
          : <ChatPanel chat={chat} />
        }
      </div>
    </div>
  );

  if (isMobile) {
    return (
      <div className="studio flex flex-col h-full bg-bg">
        <TopBar session={session} onAccount={onAccount} onSettings={onSettings} state={state} dispatch={dispatch} onMenuClick={()=>setMobileLibrary(true)} onAiClick={() => setAiPanelOpen(!aiPanelOpen)} isMobile />
        {mobileLibrary && (
            <MobileLibrary session={session} onAccount={onAccount} onSettings={onSettings} chat={chat} onChat={() => { setRightTab('chat'); setAiPanelOpen(true); }} dispatch={dispatch} onClose={()=>setMobileLibrary(false)} />
        )}
        <div className="flex-1 min-h-0">
          <PanelGroup ref={mobileGroup} direction="vertical" onLayout={sizes=>{if(sizes.length===mobileLayout.length)remember(mobileKey,sizes);}}>
            <Panel id="mobile-editor" order={1} defaultSize={mobileLayout[0]} minSize={20}><EditorPanel state={state} dispatch={dispatch}/></Panel>
            <PanelResizeHandle aria-label="Resize editor" className="resize-handle-row"/>
            {aiPanelOpen && <><Panel id="mobile-assistant" order={2} defaultSize={mobileLayout[1]} minSize={18}>{RightPanel}</Panel>
              <PanelResizeHandle aria-label="Resize assistant" className="resize-handle-row"/></>}
            <Panel id="mobile-results" order={3} defaultSize={mobileLayout.at(-1)} minSize={18}><BottomPanel state={state} dispatch={dispatch}/></Panel>
          </PanelGroup>
        </div>
      </div>
    );
  }

  return (
    <div className="studio flex flex-col h-full bg-bg">
      <TopBar session={session} onAccount={onAccount} onSettings={onSettings}
        state={state} dispatch={dispatch}
        onMenuClick={() => setSidebarOpen(!sidebarOpen)}
        onAiClick={() => setAiPanelOpen(!aiPanelOpen)}
        aiPanelOpen={aiPanelOpen} sidebarOpen={sidebarOpen}
      />
      <div className="workspace-strip"><Greeting compact name={session.name?.split(" ")[0]}/> <div className="expand-actions">
        {['editor','results'].map(name=><button key={name} className="px-2" aria-pressed={focus===name}
          onClick={()=>focusPanel(name)}>{t(focus===name?'Restore layout':name==='editor'?'Expand editor':'Expand results')}</button>)}
      </div></div>
      <div className="flex-1 overflow-hidden">
        <PanelGroup key={scope} ref={group} direction="horizontal" onLayout={sizes=>{if(sizes.length===horizontal.length)remember(hKey,sizes);}}>
          {sidebarOpen && (
            <>
              <Panel order={1} id="sidebar" defaultSize={horizontal[0]} minSize={12} maxSize={30}>
                <Sidebar session={session} onAccount={onAccount} onSettings={onSettings} chat={chat} onChat={() => { setRightTab('chat'); setAiPanelOpen(true); }} dispatch={dispatch} />
              </Panel>
              <PanelResizeHandle className="resize-handle" />
            </>
          )}
          <Panel order={2} id="center" defaultSize={horizontal[Number(sidebarOpen)]} minSize={30}>
            <PanelGroup ref={center} direction="vertical" onLayout={sizes=>remember(scope+"-vertical",sizes)}>
              <Panel collapsible id="editor" defaultSize={vertical[0]} minSize={30}>
                <EditorPanel state={state} dispatch={dispatch} />
              </Panel>
              <PanelResizeHandle className="resize-handle-row" />
              <Panel collapsible id="bottom" defaultSize={vertical[1]} minSize={20}>
                <BottomPanel state={state} dispatch={dispatch} />
              </Panel>
            </PanelGroup>
          </Panel>
          {aiPanelOpen && (
            <>
              <PanelResizeHandle className="resize-handle" />
              <Panel order={3} id="ai-panel" defaultSize={horizontal.at(-1)} minSize={18} maxSize={40}>
                {RightPanel}
              </Panel>
            </>
          )}
        </PanelGroup>
      </div>
    </div>
  );
}