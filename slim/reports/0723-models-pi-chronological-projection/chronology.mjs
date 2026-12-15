// Installed pure Pi history projections and compaction validation; no provider or tool invocations.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {realpathSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {Socket} from 'node:net';
assert.equal(process.argv.length,3);
const prefix=pathToFileURL(realpathSync(process.argv[2]+'/share/pi-runtime')+'/').href;
globalThis.fetch=Socket.prototype.connect=()=>{throw Error('unexpected network');};
const [{piMessages,assistant},{preparationFromJsonLine,preparation}]=await Promise.all([
    import(prefix+'components/pi-runtime-js/messages.mjs'),
    import(prefix+'workflow/pi-runtime/compaction.mjs'),
]);
const model=Object.freeze({id:'gpt-6.1-sol',api:'synthetic',provider:'openai-codex'});
const counts={full:0,answer:0,skip:0,sparse:0,reopen:0,invalid:0};
const observed=createHash('sha256');
function mark(key,data){counts[key]++; observed.update(JSON.stringify([key,data])+'\n');}
function deepFreeze(v){
    if(v===null||typeof v!=='object'||Object.isFrozen(v))return v;
    Object.freeze(v);Object.values(v).forEach(deepFreeze);return v;
}
function msg(id,role,parts,name=null,metadata=null){
    return {id,role,name,parts:parts.map((payload,i)=>({payload,part_id:id+'/'+i})),metadata};
}
const call=(id,name)=>({ToolCall:{call:{id,name,args:{label:name},surface:'function',raw_arguments:null}}});
const result=(id,ok,label)=>({ToolResult:{result:{call_id:id,ok,output:'out:'+label,
    error:ok?null:'err:'+label,metadata:{'pi/details':{trace:label}},
    content:[{type:'text',text:'tail:'+label},{type:'json',value:{y:false}},{type:'image',mime_type:'image/png',data:'QUJD'}],
}}});
const text=text=>({Text:{text}});
function expectedResult(r,fallback){
    const row=r.ToolResult.result;
    return {role:'toolResult',toolName:fallback,toolCallId:row.call_id,isError:!row.ok,
      content:[{type:'text',text:row.ok?row.output:row.error}, {type:'text',text:row.content[0].text},
               {type:'text',text:'{"y":false}'}, {type:'image',data:'QUJD',mimeType:'image/png'}],
      details:row.metadata['pi/details'],timestamp:0};
}
function skipPayload(messages,hint,invented='pi_before_sampling'){
    return {event:{event:'before_context',input:{token_estimate:hint,reason:invented,
              request:{model:{model:model.id,provider:'profile-alias'},reasoning:{effort:'low'},tools:[]},messages},
              output:{messages,changed:false}}};
}
let callbacks=0;
const invocation={signal:new AbortController().signal,hostCall:()=>{callbacks++;throw Error('unexpected host');}};
const keys=['late/id:1','uuid-synthetic','__proto__','constructor','0','Ж😸','space id',''];
const tags=['alpha','rename',' ','a\tb','ç','__proto__','toString',''];
let caseNo=0;
for(const early of keys)for(const delayed of keys)for(const name of tags)for(const ok of [true,false]){
    const label=caseNo++;
    const initialFallback=label%3===0?'':label%3===1?'initial':null;
    const missedFallback=label%2?'unseen':null;
    const r0=result(early,ok,0),r1=result(early,ok,1),r2=result(delayed,ok,2),r3=result(delayed,ok,3),r4=result(early,ok,4);
    const old='early/'+name,newer='new/'+name;
    const rows=[
       msg('sys','System',[text('sys')]),
       msg('r0','Tool',[r0],initialFallback),
       msg('mixed','Assistant',[call(early,old),r1,call(delayed,'must-not-be-seen'),{UnknownAfterResult:{}}],'wrong'),
       msg('r2','Tool',[r2],missedFallback),
       msg('late','Assistant',[text('visible'),call(delayed,newer)],null,{pi_usage:{input_tokens:21,output_tokens:4,cached_input_tokens:1}}),
       msg('r3','Tool',[r3],'wrong'),
       msg('r4','Tool',[r4],'wrong'),
       msg('last','User',[text('end')]),
    ];
    if(label%3===0) rows.push(msg('tail','Assistant',[text(' tail ')]));
    deepFreeze(rows);
    const projected=piMessages(rows,model);
    assert.deepEqual(projected[1],expectedResult(r0,initialFallback));
    assert.deepEqual(projected[2],expectedResult(r1,old));
    assert.deepEqual(projected[3],expectedResult(r2,early===delayed?old:missedFallback));
    assert.deepEqual(projected[5],expectedResult(r3,newer));
    assert.deepEqual(projected[6],expectedResult(r4,early===delayed?newer:old));
    assert.deepEqual(projected[4].content,[{type:'text',text:'visible'},{type:'toolCall',id:delayed,name:newer,arguments:{label:newer}}]);
    assert.equal(projected[4].usage.input,20);
    mark('full',projected);
    const rsp={messages:rows,usage:{input_tokens:8,output_tokens:4,cached_input_tokens:2,reasoning_output_tokens:1},end_turn:ok,
        finish_reason:ok?'Stop':'ToolCalls'};
    const answer=assistant(deepFreeze(rsp),model);
    assert.deepEqual(answer.content,projected.flatMap(row=>row.content));
    assert.equal(answer.usage.totalTokens,12);
    assert.equal(answer.endTurn,ok);
    assert.equal(answer.stopReason,ok?'stop':'toolUse');
    mark('answer',answer);
    const fixed=await preparationFromJsonLine(skipPayload(rows,label%2?12000:0),invocation);
    assert.deepEqual(fixed,{result:{action:'continue'}});
    mark('skip',fixed);
    const later=piMessages([rows[1],rows[3]],model);
    assert.deepEqual(later,[expectedResult(r0,initialFallback),expectedResult(r2,missedFallback)]);
    mark('reopen',later);
}
for(let i=0;i<40;i++){
    const known=result('id',true,1);
    const list=[msg('u','User',[text('x')]),,msg('a','Assistant',[call('id','known')]),,
        msg('t','Tool',[known],'fallback')];
    const native=piMessages(list,model);
    assert.equal(native.length,5);assert(!(1 in native)&&!(3 in native));
    assert.deepEqual(native[4],expectedResult(known,'known'));
    assert.deepEqual(await preparationFromJsonLine(skipPayload(list,i),invocation),{result:{action:'continue'}});
    mark('sparse',native);
}
const bads=[
    [msg('bad','User',[{NoSuchPart:{}}]),/Unsupported Pi message part: NoSuchPart/],
    [msg('bad','Invalid',[text('x')]),/Unsupported Pi history role: Invalid/],
    [msg('bad','Tool',[{ToolResult:{result:{call_id:'x',ok:true,output:'',content:[{type:'binary'}]}}}]),/Unsupported tool content: binary/],
    [msg('bad','Assistant',[{ToolCall:{call:null}}]),/Cannot destructure property 'id'/],
    [{id:'bad',role:'User',parts:null},/Cannot read properties of null/],
    [msg('bad','User',[{Context:{chunk:null}}]),/Cannot read properties of null/],
];
for(const [bad,expected] of bads)for(const end of ['start','middle','end']){
    const lead=[msg('a','Assistant',[call('x','actual')]),msg('t','Tool',[result('x',true,1)],'fallback')];
    const rows=end==='start'?[bad,...lead]:end==='end'?[...lead,bad]:[lead[0],bad,lead[1]];
    const errors=[];
    const check=e=>{assert.match(e.message,expected);errors.push([e.name,e.message]);return true;};
    assert.throws(()=>piMessages(rows,model),check);
    assert.throws(()=>assistant({messages:rows,finish_reason:'Stop'},model),check);
    await assert.rejects(preparationFromJsonLine(skipPayload(rows,0),invocation),check);
    await assert.rejects(preparation(skipPayload(rows,0),invocation),check);
    assert(errors.every(record=>JSON.stringify(record)===JSON.stringify(errors[0])));
    mark('invalid',errors);
}
assert.equal(callbacks,0);
assert.deepEqual(counts,{full:1024,answer:1024,skip:1024,sparse:40,reopen:1024,invalid:18});
console.log(JSON.stringify({counts,sha256:observed.digest('hex')}));
