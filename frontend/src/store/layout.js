export function readLayout(key,count){
  try{
    const sizes=JSON.parse(localStorage.getItem(key));
    return Array.isArray(sizes) && sizes.length===count &&
      sizes.every(n=>Number.isFinite(n) && n>=0 && n<=100) &&
      Math.abs(sizes.reduce((a,b)=>a+b,0)-100)<0.1 ? sizes:null;
  }catch{return null;}
}

export function remember(key,value){
  try{localStorage.setItem(key,JSON.stringify(value));}catch{/* Layout remains usable in memory. */}
}

export function visiblePanel(key,fallback){
  try{const saved=JSON.parse(localStorage.getItem(key));return typeof saved==='boolean'?saved:fallback;}
  catch{return fallback;}
}
