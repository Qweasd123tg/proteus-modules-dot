// node catalog.mjs BEFORE AFTER (installed prefixes, Linux Pi package).
import assert from "node:assert/strict";
import { Socket } from "node:net";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createHash } from "node:crypto";
globalThis.fetch = Socket.prototype.connect = () => { throw new Error("unexpected network"); };
assert.equal(process.argv.length,4);
const codex = "openai-codex";
const go = "opencode-go";
const rows = await Promise.all(process.argv.slice(2).map(async root=>{
  const load = path=>import(pathToFileURL(resolve(root,"share/pi-runtime",path)));
  const src = id=>"tool/pi-tools/node_modules/@earendil-works/pi-ai/dist/providers/"+id+".models.js";
  return { catalogs:{ [codex]:(await load(src(codex))).OPENAI_CODEX_MODELS, [go]:(await load(src(go))).OPENCODE_GO_MODELS },
           ...await load("workflow/pi-runtime/exports.mjs"),...await load("workflow/pi-runtime/upstream.mjs") };
}));
const ids = Object.keys(rows[0].catalogs[codex]), other = Object.keys(rows[0].catalogs[go]);
assert.equal(ids.length,8); assert.equal(other.length,32);
const overlap=ids.filter(id=>other.includes(id));
assert.deepEqual(overlap,["gpt-5.6-luna","gpt-6-luna"]);
const stats={resolved:0,absent:0,allowed:0,rejected:0,mutated:0};
const hash = createHash("sha256");
function equal(out) {
    assert.deepEqual(out[0],out[1]);
    assert.equal(JSON.stringify(out[0]),JSON.stringify(out[1]));
    hash.update(JSON.stringify(out[0])+"\n");
}
for (const name of new Set([...ids,...other,"not-here","",undefined,null,33])) {
    for (const alias of ["pi_codex","openai-codex","opencode-go","unknown",undefined]) {
        for (const catalog of [undefined,codex,go,"unknown","",null,0,false," "+go,go+" ",[go],[codex]]) {
            // Plain resolver uses JS property access, public binding requires an actual string.
            const key=catalog===undefined?codex:String(catalog);
            const good=Object.hasOwn(rows[0].catalogs[key]??{},name);
            const out=rows.map(({catalogs,resolveModel})=>{
                const ref=Object.freeze({provider:alias,model:name});
                if(good) {
                    const result=resolveModel(ref,catalog);
                    assert.equal(result,catalogs[key][name]);
                    assert.equal(result,resolveModel(ref,catalog));
                    assert.equal(result.provider,key);
                    return [result.provider,result.id,result.api,result.contextWindow,result.maxTokens];
                }
                const message="Requested model absent from selected Pi provider catalog: "+key+"/"+name;
                assert.throws(()=>resolveModel(ref,catalog),{name:"Error",message});
                return message;
            });
            equal(out); stats[good?"resolved":"absent"]++;
        }
    }
}
const slots={workflow:"pi_loop",hook:"pi_compact",context:"pi_context"};
const configs=[{},...([undefined,null,go,codex,new String(go),"Codex",["opencode-go"],[codex],false,0,{},[],"",go+" ",
                      " "+codex,"OPENCODE-GO","constructor","__proto__","toString","pi_codex","fixture"].map(catalog_provider=>({catalog_provider}))),
               {catalog_provider:go,extra:false},{implementation:go},{catalog_Provider:codex},{["__proto__"]:go}];
for (const slot of [...Object.keys(slots),"model","tool"]) for (const module_id of [...Object.values(slots),"pi_codex","other"])
for (const contract_version of ["v1","v2"]) for (const config of configs) for (const fn of ["createExport","createJsonLineExport"]) {
    const good = module_id===slots[slot] && contract_version==="v1" && (Object.keys(config).length===0 ||
        (slot!=="context"&&Object.keys(config).length===1&&Object.hasOwn(config,"catalog_provider")&&
          [undefined,codex,go].includes(config.catalog_provider)));
    const out=rows.map(api=>{
        const reads=[];
        const module_config = new Proxy(config, {
            get(t,k){reads.push(String(k));return Reflect.get(t,k);},
            ownKeys(t){reads.push("keys");return Reflect.ownKeys(t);},
        });
        const bind=()=>api[fn]({slot,module_id,contract_version,module_config});
        if(!good) {
            assert.throws(bind,{name:"Error",message:"Invalid Pi export binding"});
            return [reads,"rejected"];
        }
        const handler=bind();
        assert.equal(handler.manifest.slot,slot);
        assert.equal(handler.manifest.module_id,module_id);
        assert.equal(handler.manifest.composition,slot==="hook"?"ordered_many":"select_one");
        assert.throws(()=>handler.invoke("invalid",{},{}),{name:"Error",message:"Unsupported Pi invocation invalid"});
        return [reads,handler.manifest];
    });
    equal(out); stats[good?"allowed":"rejected"]++;
}
// Keep the binding live: do not capture a provider at initialization.
for (const fn of ["createExport","createJsonLineExport"]) {
    const cfg={catalog_provider:go};
    const hooks=rows.map(api=>api[fn]({slot:"hook",module_id:"pi_compact",contract_version:"v1",module_config:cfg}));
    for(const route of [go,codex,undefined,go]) {
        cfg.catalog_provider=route;
        for (const id of ["deepseek-v4.1-flash","gpt-6.1-sol",...overlap]) {
            const out=await Promise.all(hooks.map(async (hook,i)=>{
                const req={event:{event:"before_context",input:{token_estimate:1,request:{model:{provider:"alias",model:id}}},
                                   output:{changed:false,messages:[]}}};
                const run=()=>hook.invoke("hook.invoke",req,{hostCall:()=>{throw Error("unexpected host call")}});
                if (Object.hasOwn(rows[i].catalogs[route??codex],id)) {
                    const result=await run();
                    assert.deepEqual(result,{result:{action:"continue"}});
                    return result;
                }
                const message="Requested model absent from selected Pi provider catalog: "+(route??codex)+"/"+id;
                await assert.rejects(run,{name:"Error",message});
                return message;
            }));
            equal(out);stats.mutated++;
        }
    }
}
console.log(JSON.stringify({...stats,sha256:hash.digest("hex")}));
