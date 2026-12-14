import {Brand} from './Identity';
import {WorkspaceNav} from './WorkspaceNav';
import {usePreferences} from '../store/preferences';
import { PanelLeft, PanelRight } from 'lucide-react';
import clsx from 'clsx';
import { ACTIONS } from '../store/useAppState';

const MODES = [
  { id: 'query',     label: 'Query'    },
  { id: 'auto', label: 'Auto' },
  { id: 'debug',     label: 'Debug'    },
  { id: 'optimize',  label: 'Optimize' },
  { id: 'explain',   label: 'Explain'  },
  { id: 'nl_to_sql', label: 'Natural Language' },
];

export default function TopBar({
  state, dispatch, session, onAccount,onSettings,
  onMenuClick, onAiClick,
  aiPanelOpen, sidebarOpen, isMobile,
}) {
  const {t}=usePreferences();
  const handleModeClick = (modeId) => {
    dispatch({ type: ACTIONS.SET_ACTIVE_MODE, payload: modeId });
  };

  return (
    <div className="work-head">
      {/* Left */}
      <div className="flex items-center gap-3">
        <button aria-label="Toggle sidebar" title="Toggle sidebar" onClick={onMenuClick} className="btn-ghost p-1.5">
          <PanelLeft size={17} />
        </button>
        <Brand/>
      </div>

      {/* Center — mode tabs */}
      {!isMobile && (
        <div className="mode-list">
          {MODES.map((m) => (
            <button
              aria-pressed={state.activeMode===m.id} key={m.id}
              onClick={() => handleModeClick(m.id)}
              className={clsx(
                'px-3 py-1 rounded-md text-xs font-semibold transition-all duration-150',
                state.activeMode === m.id
                  ? 'bg-accent text-black'
                  : 'text-gray-400 hover:text-white'
              )}
            >
              {t(m.label)}
            </button>
          ))}
        </div>
      )}

      {isMobile && (
        <select aria-label="Query mode" className="bg-surface text-xs" value={state.activeMode}
          onChange={event => handleModeClick(event.target.value)}>
          {MODES.map(m => <option key={m.id} value={m.id}>{t(m.label)}</option>)}
        </select>
      )}

      {/* Right */}
      <div className="flex items-center gap-2">
        {(isMobile||!sidebarOpen) && <WorkspaceNav {...{session,onAccount,onSettings}}/>}
        {/* AI panel toggle */}
        <button
          onClick={onAiClick}
          className={clsx('btn-ghost p-1.5', aiPanelOpen && 'text-accent')}
          title="Toggle AI Panel"
        >
          <PanelRight size={17} />
        </button>
      </div>
    </div>
  );
}