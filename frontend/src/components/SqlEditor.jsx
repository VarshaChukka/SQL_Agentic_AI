import Editor, { loader } from '@monaco-editor/react';
import * as monaco from 'monaco-editor/esm/vs/editor/editor.api';
import 'monaco-editor/esm/vs/basic-languages/sql/sql.contribution';
import EditorWorker from 'monaco-editor/esm/vs/editor/editor.worker?worker';
import 'monaco-editor/esm/vs/editor/editor.all';

self.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

for(const [name,base,bg,fg,keyword,string,comment] of [
  ['atelier-day','vs','#fffdf8','#302d29','#953f2a','#3c674b','#756d61'],
  ['atelier-night','vs-dark','#2c2925','#f5ecde','#edac91','#b4cdaf','#b4aa9b']
]){
  monaco.editor.defineTheme(name,{base,inherit:true,rules:[
    {token:'keyword',foreground:keyword.slice(1),fontStyle:'bold'},
    {token:'operator',foreground:fg.slice(1)},{token:'delimiter',foreground:fg.slice(1)},
    {token:'number',foreground:string.slice(1)},{token:'identifier',foreground:fg.slice(1)},
    {token:'predefined',foreground:keyword.slice(1)},
    {token:'string',foreground:string.slice(1)},{token:'comment',foreground:comment.slice(1),fontStyle:'italic'}],
    colors:{'editor.background':bg,'editor.foreground':fg,'editorLineNumber.foreground':comment,
      'editor.lineHighlightBackground':base==='vs'?'#f5f0e7':'#38332d','editorCursor.foreground':keyword}});
}
export default Editor;
