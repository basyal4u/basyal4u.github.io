const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.resolve(__dirname,'..');
const data = JSON.parse(readFileSync(path.join(root,'data/news.json'),'utf8')).items;

test('ML/DL matches the AI & ML category and tag, including exact Machine Learning entries',()=>{
 const src = readFileSync(path.join(root,'assets/js/news.js'),'utf8');
 const ctx = {localStorage:{getItem:()=>null},document:{readyState:'loading',addEventListener(){}},Date,URL,Set};
 vm.createContext(ctx);
 vm.runInContext(src.replace(/\}\)\(\);\s*$/, 'globalThis.filterTest={state,matches};})();'),ctx);
 const {state,matches} = ctx.filterTest;
 state.topic='Machine Learning';
 for (const item of [{id:'a',category:'AI & ML'},{id:'b',tags:['AI & ML']},{id:'c',category:'Machine Learning'},{id:'d',tags:['Machine Learning']}]) assert.equal(matches(item),true);
 assert.equal(Boolean(matches({id:'e',category:'Business',tags:['Business']})),false);
 const expected=data.filter(x=>['Machine Learning','AI & ML'].includes(x.category)||x.tags?.some(t=>['Machine Learning','AI & ML'].includes(t)));
 assert.equal(data.filter(matches).length,expected.length);
 assert.ok(expected.length>0,'fixture contains ML/DL signals');
 state.topic='Saved';state.saved.add('a');
 assert.equal(matches({id:'a'}),true);
 assert.equal(Boolean(matches({id:'b'})),false);
 state.topic='All';state.query='agent';
 assert.equal(matches({title:'AI Agent test'}),true);
 assert.equal(matches({title:'Other story'}),false);
});
