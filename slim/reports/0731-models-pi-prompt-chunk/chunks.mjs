// Installed Pi context/loop with a synchronous synthetic resource projection
// and explicitly gated reload. The separate wire trial uses the actual loader.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {realpathSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {registerHooks} from 'node:module';
import {Socket} from 'node:net';
assert.equal(process.argv.length,3);
const root=pathToFileURL(realpathSync(process.argv[2]+'/share/pi-runtime')+'/').href;
globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
let fixture;
const counter={context:0,prompt:0,cancel:0,default:0};
const hash=createHash('sha256');
const mark=(name,data)=>{counter[name]++;hash.update(JSON.stringify([name,data])+'\n');};
const notes=key=>fixture.reads.push(key);
globalThis.__resourceFixture={
    DefaultResourceLoader:class {
        constructor(opts){
            notes('construct');
            assert.equal(opts.cwd,'/test-project');
            assert.equal(opts.settingsManager,'memory');
            for(const k of ['noExtensions','noSkills','noPromptTemplates','noThemes'])assert.equal(opts[k],true);
        }
        async reload(){notes('reload');if(fixture.pending)await fixture.pending;}
        getAgentsFiles(){notes('agents');return {agentsFiles:fixture.agents};}
        getSystemPrompt(){notes('system');return fixture.system;}
        getSystemPromptSource(){notes('system-source');return fixture.systemSource;}
        getAppendSystemPrompt(){notes('append');return fixture.append;}
        getAppendSystemPromptSources(){notes('append-source');return fixture.appendSources;}
    },
    SettingsManager:{inMemory(){notes('settings');return 'memory';}},
};
let hooks=0;
registerHooks({load(url,context,next){
    const r=next(url,context);
    if(url!==root+'workflow/pi-runtime/context.mjs')return r;
    const source=String(r.source);
    const pattern=/import \{ DefaultResourceLoader, SettingsManager \} from "\.\/(?:upstream|sdk-context)\.mjs";/g;
    assert.equal([...source.matchAll(pattern)].length,1);
    hooks++;
    return {...r,source:source.replace(pattern,'const { DefaultResourceLoader, SettingsManager } = globalThis.__resourceFixture;')};
}});
const [{context},{workflow}]=await Promise.all([
    import(root+'workflow/pi-runtime/context.mjs'),import(root+'workflow/pi-runtime/loop.mjs'),
]);
assert.equal(hooks,1);
const cwd='/test-project';
const request={task:{cwd,text:'fixture'}};
const signal=new AbortController().signal;
const form=(source,path,content,meta)=>({source,path,content,render_mode:'verbatim',score:null,metadata:meta});
const files=['/test-project/AGENTS.md','/test-project/sub/AGENTS.md','/agent/AGENTS.md','/test-project/日本語.md'];
const texts=['','fragment','\ufeffraw ',' line1\nline2\r\n😀\n'];
const sysSources=[undefined,null,{path:null},{path:'/agent/SYSTEM.md'},{path:''},{path:'/project/♯.md'}];
for(let m=0;m<4;m++)for(const system of [undefined,...texts])for(const systemSource of sysSources)for(let a=0;a<5;a++){
    const agents=files.slice(0,m).map((path,i)=>({path,content:texts[i]}));
    const append=texts.slice(0,a);
    const appendSources=files.slice(0,a).map((n,i)=>i%2===0?{path:n}:null);
    fixture={agents,system,systemSource,append,appendSources,reads:[]};
    const actual=await context(request,{signal});
    const expected=agents.map(f=>form('pi:project_context',f.path,f.content,null));
    const reads=['settings','construct','reload','agents','system'];
    if(system!==undefined){
        reads.push('system-source');
        expected.push(form('pi:system_prompt',systemSource?.path??null,system,{'pi/prompt':'system'}));
    }
    reads.push('append');
    for(const [i,text] of append.entries()){
        reads.push('append-source');
        expected.push(form('pi:append_system_prompt',appendSources[i]?.path??null,text,{'pi/prompt':'append'}));
    }
    const want={result:{summary:null,token_estimate:null,chunks:expected}};
    assert.deepEqual(actual,want);
    assert.equal(JSON.stringify(actual),JSON.stringify(want));
    assert.deepEqual(fixture.reads,reads);
    mark('context',[actual,reads]);
}
const ctl=new AbortController();
fixture={reads:[]};
ctl.abort(Error('fixture pre-abort'));
await assert.rejects(context(request,{signal:ctl.signal}),/fixture pre-abort/);
assert.deepEqual(fixture.reads,[]);
mark('cancel',fixture.reads);
const during=new AbortController(),reload=Promise.withResolvers();
fixture={reads:[],pending:reload.promise};
const waiting=context(request,{signal:during.signal});
assert.deepEqual(fixture.reads,['settings','construct','reload']);
during.abort(Error('fixture abort during reload'));
reload.resolve();
await assert.rejects(waiting,/fixture abort during reload/);
assert.deepEqual(fixture.reads,['settings','construct','reload']);
mark('cancel',fixture.reads);

const message=(id,role,text)=>({id,role,parts:[{part_id:id+'-part',payload:{Text:{text}}}],metadata:null});
const reference={provider:'profile-selected',model:'gpt-6.1-sol'};
const task={cwd,text:'synthetic'};
const history=[message('user','User','request')];
async function prompt(chunks){
    let sampled;const trace=[];
    const result=await workflow({task,history,runtime:{model_ref:reference,reasoning:{},instructions:[]}},
        {signal,async hostCall(method,p){
            trace.push(method);
            if(method==='host.events.emit')return {};
            if(method==='host.context.build')return {chunks,token_estimate:0};
            if(method==='host.tools.select')return {output:{tools:[],metadata:null},candidates:[]};
            if(method==='host.context.prepare')return {output:{messages:p.input.messages,changed:false},target:null};
            if(method==='host.model.stream.start'){
                sampled=p.request;
                assert.equal(sampled.model,reference);
                return {stream_id:'synthetic'};
            }
            if(method==='host.model.stream.next')return {type:'response',response:{
                messages:[message('assistant','Assistant','done')],finish_reason:'Stop',tool_calls:[],usage:{input_tokens:1,output_tokens:2}
            }};
            if(method==='host.history.checkpoint')return {revision:null};
            throw Error('unexpected external action: '+method);
        }});
    assert.equal(result.status,'success',JSON.stringify(result.failure));
    assert.equal(trace.filter(m=>m==='host.model.stream.start').length,1);
    return {text:sampled.instructions.at(-1).text,trace};
}
const unknown=[undefined,null,'',false,0,'vendor','System','append ',{},[],true,7];
const roles=['pi:project_context','pi:system_prompt','pi:append_system_prompt','alias:unmapped'];
const path='/test-project/fixture-not-read.md';
let serial=0;
for(const marker of unknown)for(const origin of roles)for(let version=0;version<4;version++){
    const tag='MARK'+serial+++'#';
    const rows=[
        form(origin,path,tag+'R0',{'pi/prompt':marker}),
        form(roles[(version+1)%4],path,tag+'A',{'pi/prompt':'append'}),
        form(origin,path,tag+'S0',{'pi/prompt':'system'}),
        form(roles[version],path,tag+'S1',{'pi/prompt':'system'}),
        form(origin,path,tag+'B',{'pi/prompt':'append'}),
        form('pi:system_prompt',path,tag+'P',null),
    ];
    if(version%2)rows.reverse();
    const before=JSON.stringify(rows);
    const done=await prompt(rows);
    const found=key=>done.text.split(tag+key).length-1;
    assert.equal(found(version%2?'S1':'S0'),1);
    assert.equal(found(version%2?'S0':'S1'),0);
    assert.equal(found('A'),1);assert.equal(found('B'),1);assert.equal(found('P'),1);
    assert.equal(found('R0'),marker?0:1);
    assert.equal(done.text.indexOf(tag+'A')<done.text.indexOf(tag+'B'),version%2===0);
    assert(done.text.startsWith(tag+(version%2?'S1':'S0')));
    assert.match(done.text,/<project_context>/);
    assert.equal(JSON.stringify(rows),before);
    mark('prompt',done);
}
for(const origin of roles){
    const d=await prompt([form(origin,path,'UNMARKED_SOURCE_ONLY',null)]);
    assert.match(d.text,/You are a coding assistant running inside pi/);
    assert.match(d.text,/<project_context>[\s\S]*UNMARKED_SOURCE_ONLY/);
    mark('default',d);
}
assert.deepEqual(counter,{context:600,prompt:192,cancel:2,default:4});
console.log(JSON.stringify({counts:counter,sha256:hash.digest('hex')}));
