import test from 'node:test';
import assert from 'node:assert/strict';
import {translate} from '../src/store/translations.js';
import {readLayout,remember,visiblePanel} from '../src/store/layout.js';

test('layouts validate saved dimensions and isolate owners',()=>{
  const values=new Map();
  globalThis.localStorage={getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v)};
  try{
    remember('member-vertical',[45,55]);remember('member-sidebar',false);
    assert.deepEqual(readLayout('member-vertical',2),[45,55]);
    assert.equal(readLayout('guest-vertical',2),null);
    assert.equal(visiblePanel('member-sidebar',true),false);
    for(const invalid of [[60],[-5,105],[40,40],['50',50],{}]){
      remember('member-vertical',invalid);assert.equal(readLayout('member-vertical',2),null);
    }
  }finally{delete globalThis.localStorage;}
});
test('initial interface locales have independent dictionaries and English fallback',()=>{
  for(const key of ['Settings','Language','Account','Execution Plan','History management']){
    assert.equal(translate('en',key),key);
    assert.match(translate('hi',key),/[\u0900-\u097f]/);
    assert.match(translate('te',key),/[\u0c00-\u0c7f]/);
  }
  assert.equal(translate('te','Untranslated fixture'),'Untranslated fixture');
});
