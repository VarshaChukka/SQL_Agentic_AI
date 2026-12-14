import {usePreferences} from '../store/preferences';

export default function PublicAppearance(){
  const {values,setPublic,t}=usePreferences();
  return <div className="flex flex-wrap gap-3 mb-4 text-xs">
    <label>{t('Theme')} <select value={values.theme} onChange={e=>setPublic('theme',e.target.value)} className="bg-surface">
      {['system','light','dark'].map(v=><option value={v} key={v}>{t(v)}</option>)}</select></label>
    <label>{t('Interface language')} <select value={values.locale} onChange={e=>setPublic('locale',e.target.value)} className="bg-surface">
      {Object.entries({en:'English',hi:'हिन्दी',te:'తెలుగు'}).map(([v,name])=><option value={v} key={v}>{name}</option>)}</select></label>
  </div>;
}
