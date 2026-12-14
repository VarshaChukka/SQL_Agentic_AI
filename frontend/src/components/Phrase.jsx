import {usePreferences} from '../store/preferences';
export default function Phrase({children}){
  return usePreferences().t(children);
}
