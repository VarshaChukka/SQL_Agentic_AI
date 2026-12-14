import { useRef, useState } from 'react';
import api, { sendChatMessage, errorMessage } from '../api/client';

export function useChat(state,storeChats=true) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [title, setTitle] = useState('');
  const [error, setError] = useState('');
  const selected = useRef(null);
  const generation = useRef(0);
  const sending = useRef(false);
  const [retryData, setRetryData] = useState(null);
  function reset(id = null) {
    selected.current = id;
    generation.current++;
    sending.current = false;
    setRetryData(null);
    setMessages([]); setInput(''); setTitle(''); setError(''); setLoading(false);
  }
  async function open(id) {
    reset(id);
    const version = generation.current;
    setLoading(true); sending.current = true;
    try {
      let after = 0;
      const rows = [];
      while (true) {
        const { data } = await api.get('/api/conversations/' + id, { params: { after } });
        if (generation.current !== version) return;
        rows.push(...data.items); setTitle(data.title);
        if (!data.more) break;
        after = rows.at(-1).id;
      }
      setMessages(rows);
    } catch (err) {
      if (generation.current === version) setError(errorMessage(err));
    } finally {
      if (generation.current === version) { setLoading(false); sending.current = false; }
    }
  }
  async function send(text, retry = false) {
    const msg = (text || input).trim();
    if (sending.current || (!retry && !msg)) return;
    const data = retry ? retryData : {message:msg, context_sql:state.sql || null,
      temporary:!storeChats, history:storeChats?[]:messages.slice(-12).map(m=>({role:m.role,content:m.content.slice(0,1500)})),
      conversation_id:selected.current || crypto.randomUUID(), request_id:crypto.randomUUID(), create:!selected.current};
    if (!data) return;
    const version = generation.current;
    selected.current = data.conversation_id;
    setRetryData(data);
    sending.current = true; setLoading(true); setInput(''); setError('');
    if (!retry) setMessages(prev => [...prev,{role:'user',content:msg,id:data.request_id}]);
    try {
      const result = await sendChatMessage(data);
      if (generation.current === version) {
        setMessages(prev => [...prev,{role:'assistant',content:result.reply,id:data.request_id+'-reply'}]);
        setTitle(current => current || data.message.slice(0,80));
        setRetryData(null);
      }
    } catch (err) {
      if (generation.current === version) setError(errorMessage(err));
    } finally {
      window.dispatchEvent(new Event('threads-changed'));
      if (generation.current === version) { sending.current=false; setLoading(false); }
    }
  }
  async function newChat() {
    reset();
    if(!storeChats)return;
    const version = generation.current;
    setLoading(true); sending.current = true;
    try {
      const {data} = await api.post('/api/conversations',{id:crypto.randomUUID()});
      if (generation.current === version) await open(data.id);
      window.dispatchEvent(new Event('threads-changed'));
    } catch (err) {
      if (generation.current === version) { setError(errorMessage(err)); setLoading(false); sending.current=false; }
    }
  }
  return { messages,input,setInput,loading,send,open,newChat,reset,title,error,selected,retry:retryData };
}
