import {useEffect,useRef} from 'react';
import Sidebar from './Sidebar';

export default function MobileLibrary({onClose,...props}){
  const dialog=useRef(null);
  useEffect(()=>{
    const el=dialog.current;
    el.showModal();
    return ()=>el.close();
  },[]);
  return <dialog ref={dialog} aria-label="Workspace library" className="mobile-library" onCancel={onClose}>
    <Sidebar {...props} onClose={onClose}/>
  </dialog>;
}
