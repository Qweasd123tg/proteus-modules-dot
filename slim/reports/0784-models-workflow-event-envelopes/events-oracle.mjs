import assert from 'node:assert/strict';
import { Socket } from 'node:net';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import {createHash} from 'node:crypto';

globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
const [left,right]=process.argv.slice(2);
const load=(tag,provider)=>import(pathToFileURL(resolve(tag,'workflow',provider==='pi'?'pi-runtime/loop.mjs':'opencode-runtime/workflow.mjs')).href);
const UUID=/\b[0-9a-f]{8}-[0-9a-f]{4}-[47][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\b/g;
const encode=o=>JSON.stringify(o).replace(UUID,'<random-id>');
const hash=createHash('sha256');
const observedEvents=["TaskReceived","ContextBuilt","ModelRequestPrepared","ModelResponseReceived","TurnFinished"];
let cases=0;
const row=(id,role,text)=>({id,role,phase:null,name:null,tool_call_id:null,metadata:null,
    parts:[{part_id:'part-'+id,provenance:role==='User'?'user':'model',scope:'conversation',payload:{Text:{text}}}]});
const task=({cwd:'/fixture',text:'schedule data'});
const ackError='Synthetic host rejected ';
async function trial(api,provider,profile,mode,ackMode){
    const ctrl=new AbortController();
    const log=[],chron=[];
    const history=[row('user','User','fixture')];
    const answer=row('result','Assistant','Visible answer');
    const runtime={model_ref:{provider:profile,model:provider==='pi'?'gpt-5.6-luna':'deepseek-v4.1-flash'},
                   instructions:[],reasoning:{effort:'high'},max_input_tokens:128000};
    const seen=[];
    let finished;
    const res=await api.workflow({task,history,runtime},{
        signal:ctrl.signal,catalogProvider:profile,
        hostCall(method,params) {
            log.push([method,structuredClone(params)]);
            if(method==='host.events.emit'){
                const name=Object.keys(params.event)[0];
                seen.push(name);
                assert.deepEqual(Object.keys(params),['event']);
                if(name==='TaskReceived')assert.equal(params.event.TaskReceived.task,task);
                if(name==='ContextBuilt')assert.deepEqual(params.event.ContextBuilt,{chunks:0,token_estimate:14});
                if(name==='ModelResponseReceived')assert.deepEqual(params.event.ModelResponseReceived,{finish_reason:'Stop'});
                if(name==='TurnFinished')finished=params.event.TurnFinished.output;
                if(mode==='fail-'+name&&ackMode==='throw')throw Error(ackError+name);
                if(ackMode==='plain')return {};
                const settle=(resolve,reject)=>{
                    chron.push(name+':then');
                    if(mode==='abort-'+name)ctrl.abort(Error('Synthetic cancellation at '+name));
                    if(mode==='fail-'+name)reject(Error(ackError+name));
                    else resolve({});
                    const enqueue=left=>{
                        if(left===0)return;
                        queueMicrotask(()=>{chron.push(name+':tick'+left);enqueue(left-1);});
                    };
                    enqueue(5);
                };
                return ackMode==='promise'
                    ? new Promise((resolve,reject)=>queueMicrotask(()=>settle(resolve,reject)))
                    : {then:settle};
            }
            chron.push(method);
            if(method==='host.context.build')
                return mode==='malformed-context'?null:{chunks:[],token_estimate:14};
            if(method==='host.tools.select')return {output:{tools:[],metadata:null},candidates:[]};
            if(method==='host.context.prepare')return {output:{messages:params.input.messages,changed:false},target:null};
            if(method==='host.model.stream.start')return {stream_id:'fixture'};
            if(method==='host.model.stream.next')return {type:'response',response:{messages:[answer],tool_calls:[],
                finish_reason:'Stop',usage:{input_tokens:12,output_tokens:3}}};
            if(method==='host.history.checkpoint')return {revision:null};
            throw Error(method);
        },
    });
    // Allow the deliberately queued observer microtasks to finish, not a timer race.
    for(let i=0;i<7;i++)await Promise.resolve();
    if(mode==='normal'){
        assert.equal(res.status,'success',JSON.stringify(res.failure));
        assert.equal(res.result.output,finished);
        assert.deepEqual(seen,observedEvents);
        assert.ok(log.some(([m,p])=>m==='host.history.checkpoint'&&p.history.new_messages[0].id==='result'));
    }else if(mode.startsWith('fail-')){
        const rejected=mode.slice(5);
        assert.deepEqual(seen,observedEvents.slice(0,observedEvents.indexOf(rejected)+1));
        assert.match(res.failure.message,/Synthetic host rejected/);
        assert.equal(res.status,'error');
        if(rejected!=='TurnFinished')assert.ok(!log.some(([method])=>method==='host.history.checkpoint'));
    }else if(mode==='malformed-context'){
        assert.equal(res.status,'error');
        assert.match(res.failure.message,/reading 'chunks'/);
        assert.deepEqual(seen,['TaskReceived']);
    }else if(mode==='abort-ModelRequestPrepared'){
        assert.equal(res.status,'error');
        assert.ok(!log.some(([method])=>method==='host.model.stream.next'||method==='host.history.checkpoint'));
    }
    return {result:res,log,chron};
}
for(const provider of ['pi','opencode']){
    const [ref,candidate]=await Promise.all([load(left,provider),load(right,provider)]);
    for(const profile of provider==='pi'?['openai-codex','opencode-go']:['opencode','opencode-go']){
        const pairs=[
            ['normal','plain'],['normal','thenable'],['normal','promise'],['malformed-context','thenable'],['abort-ModelRequestPrepared','thenable'],
            ...observedEvents.flatMap(e=>[['fail-'+e,'thenable'],['fail-'+e,'throw'],['fail-'+e,'promise']]),
        ];
        for(const [mode,ackMode] of pairs){
            const a=await trial(ref,provider,profile,mode,ackMode),b=await trial(candidate,provider,profile,mode,ackMode);
            assert.equal(encode(b),encode(a),[provider,profile,mode,ackMode]);
            hash.update(mode+':'+encode(a)+'\n');
            cases++;
        }
    }
}
// The new owner forwards the actual host callback value; it must never add a promise.
const Events=await import(pathToFileURL(resolve(right,'components/module-runtime-js/workflow-events.mjs')).href);
const marker=Promise.resolve('fixture ACK');
for(const [fn,payload] of [
    [Events.taskReceived,task], [Events.contextBuilt,{chunks:[],token_estimate:null}],
    [Events.modelResponseReceived,'Stop'], [Events.turnFinished,{text:'fixture'}],
]) assert.equal(fn((method)=>{assert.equal(method,'host.events.emit');return marker;},payload), marker);
console.log(left,right,cases,hash.digest('hex'));
