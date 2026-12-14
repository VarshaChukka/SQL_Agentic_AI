import { createContext, useContext } from 'react';
export const defaults = {theme:'system',locale:'en',language:'auto',detail:'balanced',expertise:'intermediate',
  formatting:'preserve',voice:false,security_events:true,completion_events:true,browser_alerts:false,
  store_queries:true,store_chats:true,query_days:90,chat_days:90,guest_transfer:'ask'};
export const PreferencesContext = createContext({values:defaults, light:false,t:s=>s});
export const usePreferences = () => useContext(PreferencesContext);
