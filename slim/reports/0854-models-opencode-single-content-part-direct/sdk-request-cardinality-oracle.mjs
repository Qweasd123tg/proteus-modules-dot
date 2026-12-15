/** Real pinned SDK request class with 0/1/many part histories and async IO edges. */
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { tmpdir } from 'node:os';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { deepStrictEqual, strictEqual, ok } from 'node:assert/strict';

const [tag,before,after]=process.argv.slice(2);
const mount=prefix=>resolve(prefix,"share/opencode-runtime");
const from=(prefix,sub)=>import(pathToFileURL(resolve(mount(prefix),sub)).href);
const { LanguageModel, LLMRequest, Message, LLM } = await from(before,"workflow/opencode-runtime/node_modules/@opencode/ai/dist/index.js");
const { Schema } = await from(before,"workflow/opencode-runtime/node_modules/effect/dist/index.js");
const [old,changed]=await Promise.all([before,after].map(async t=>(await from(t,"model/opencode-provider/messages.mjs")).toNativeRequest));
const model = LanguageModel.make({ id: 'native-fixture', provider: 'synthetic-provider', route: {} });
const signature = createHash("sha256");
const dir=await mkdtemp(join(tmpdir(),"cardinality-"));
const file=join(dir,"pixel.png");
await writeFile(file,Buffer.from("synthetic finite fixture"));
const marker="/definitely-missing-fixture-image.png";
const clone=structuredClone;
const text=value=>({Text:{text:value}});
const reason=value=>({Reasoning:{text:value,signature:"opaque signature"}});
const chunk=value=>({Context:{chunk:{source:"synthetic",path:"x/π.txt",content:value,
    render_mode:"source_annotated",score:null,metadata:null}}});
const fileRef=value=>({FileRef:{path:"x/π.txt",content:value}});
const image=(path,data)=>({Image:{image:{mime_type:"image/png",path,data}}});
const toolCall=(name,id="one")=>({ToolCall:{call:{id,name,args:{path:"synthetic",depth:2},surface:"function",raw_arguments:"{not replayed}"}}});
const toolResult=(id="one")=>({ToolResult:{result:{call_id:id,ok:true,output:"fixture",error:null,metadata:null,
    content:[{type:"json",value:{code:2,quiet:true}},{type:"image",mime_type:"image/png",data:"eA=="}]}}});
const msg=(ident,role,payloads,extra={})=>({id:ident,role,phase:null,name:null,tool_call_id:null,metadata:null,
    parts:payloads.map((payload,i)=>({part_id:ident+"-"+i,provenance:"synthetic",scope:"conversation",payload})),...extra});
const pText=text("");
const unknown={Opaque:{format:"vendor-private",data:{unsupported:true}}};
const stock=()=>[pText,text("line π\n blank 🚀"),reason("thought"),chunk("no elevation"),fileRef("cached file"),image(undefined,"eA=="),
    toolCall("read"),toolResult(),unknown];
function request(messages,n=0) {
    return {
        model:{provider:"explicit profile",model:"native-fixture"}, response_format:"Text", tool_choice:n&1?"None":"Auto",
        instructions:n%3?[{kind:"System",text:"System unchanged π",priority:13}]:[],
        messages,tools:n&1?[{name:"read",description:"Local fixture only",input_schema:{type:"object"},surface:{kind:"function",strict:false,output_schema:null}}]:[],
        reasoning:{effort:n%2?"high":"low",summary:false},
        limits:{max_input_tokens:987,max_output_tokens:n%2?16:null},
        sampling:{temperature:n%2?0:null,top_p:n%7?0.9:null},
        client_metadata:n%9===0?{session_id:"  same-session  "}:{},
        cache:{cache_context:n%2===0,cache_instructions:n%3===0,routing_key:n%6===0?"fixture-cache-key":null}
    };
}

let count=0, accepted=0, refused=0, empty=0,single=0,multi=0;
async function compare(label,task,check=()=>{}) {
    const read=async fn=>{
        try {
            const result=await task(fn);
            ok(result instanceof LLMRequest);
            for(const m of result.messages) {
                ok(m instanceof Message);
                ok(Array.isArray(m.content));
            }
            return {value:result};
        } catch(error) {
            return {error:[error.name,error.code??null,error.message.replaceAll(dir,"<dir>")]};
        }
    };
    const a=await read(old),b=await read(changed);
    deepStrictEqual(a,b,label);
    strictEqual(JSON.stringify(a),JSON.stringify(b),label);
    check(b);
    count++;
    if(b.error) refused++;
    else {
        accepted++;
        for(const m of b.value.messages) {
            if(!m.content.length) empty++;
            else if(m.content.length===1) single++;
            else multi++;
        }
    }
    signature.update(JSON.stringify([label,b]).replaceAll(dir,"<dir>")+"\n");
}
const values=stock(), names=["System","Developer","User","Assistant","Tool","FixtureUnknown"];
try {
    for(let i=0;i<2048;i++) {
        const len=i%7, payloads=Array.from({length:len},(_,j)=>values[((i>>3)+j*5)%values.length]);
        const source=request([
            msg("empty","User",[]),msg("at-"+i,names[i%names.length],payloads,{name:"read"}),
            msg("last","User",[text("last known row")]),
        ],i);
        const providerID=i%6===0?"opencode-go":"fixture";
        await compare("generated-"+i,fn=>fn(clone(source),model,{modelInfo:{providerID}}));
    }
    const metadata={opencode_native:{header:{providerMetadata:{fixture:{id:"stable"}},metadata:{author:"fixture"}},
        parts:[{type:"reasoning",encrypted:"must not override signature",metadata:{flag:"public"},providerMetadata:{fixture:{seal:"signed"}},text:"ignore noncanonical"}]}};
    await compare("signed-singleton",fn=>fn(request([msg("signed","Assistant",[reason("authority")],{metadata})]),model),
        ({value})=>{
            strictEqual(value.messages[0].content[0].encrypted,"opaque signature");
            strictEqual(value.messages[0].content[0].text,"authority");
            strictEqual(value.messages[0].content[0].metadata.flag,"public");
        });
    await compare("typed-metadata-mismatch",fn=>fn(request([msg("text","User",[text("visible")],{metadata})]),model),
        ({error})=>strictEqual(error[2],"Native history part type does not match canonical content"));
    await compare("future-call-last-wins",fn=>fn(request([
        msg("result","Tool",[toolResult()]),msg("older","Assistant",[toolCall("candidate")]),msg("newer","Assistant",[toolCall("read")])
    ]),model),({value})=>strictEqual(value.messages[0].content[0].name,"read"));
    await compare("read-then-append",async fn=>{
        const history=msg("image","User",[image(file)]);
        const output=fn(request([history]),model);
        queueMicrotask(()=>history.parts.push(msg("append","User",[text("append after async file began")]).parts[0]));
        return output;
    },({value})=>deepStrictEqual(value.messages[0].content.map(p=>p.type),["media","text"]));
    await compare("cancel-in-file",async fn=>{
        const c=new AbortController();
        const output=fn(request([msg("image","User",[image(file),text("after")])]),model,{signal:c.signal});
        queueMicrotask(()=>c.abort());
        return output;
    },({error})=>strictEqual(error[0],"AbortError"));
    await compare("empty-message",fn=>fn(request([msg("empty","User",[])]),model),
        ({value})=>strictEqual(value.messages[0].content.length,0));
    await compare("invalid-later-before-file",fn=>fn(request([
        msg("image","User",[image(marker)]),msg("bad","Assistant",[{ToolCall:{call:null}}])
    ]),model),({error})=>{
        strictEqual(error[0],"TypeError");
        ok(!error[2].includes("ENOENT"),error);
    });
    await compare("missing-file",fn=>fn(request([msg("image","User",[image(marker)])]),model),
        ({error})=>strictEqual(error[1],"ENOENT"));
    await compare("header-options",fn=>fn(request([msg("r","Tool",[toolResult()],{name:"Fixture tool"})],9),model,
                    {modelInfo:{providerID:"opencode-go"}}),
        ({value})=>{
            strictEqual(value.http.headers["x-opencode-session-id"],"  same-session  ");
            strictEqual(value.toolChoice.type,"none");
            strictEqual(value.generation.maxTokens,16);
        });
    strictEqual(count,2057);
    const raw={id:"test",role:"assistant",content:{type:"text",text:"canonical"}};
    const scalar=Message.make(raw);
    deepStrictEqual(scalar,Message.make({...raw,content:[raw.content]}));
    deepStrictEqual(LLM.request({model,messages:[raw]}), LLM.request({model,messages:[{...raw,content:[raw.content]}]}));
    console.log(tag,count,accepted,refused,empty,single,multi,signature.digest("hex"));
} finally {
    await rm(dir,{recursive:true,force:true});
}
