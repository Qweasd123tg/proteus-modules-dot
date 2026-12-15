// Use the Node executable installed by the OpenCode package; pass BEFORE AFTER prefixes.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { Socket } from "node:net";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
globalThis.fetch = Socket.prototype.connect = () => { throw Error("unexpected network"); };
assert.equal(process.argv.length, 4);
const pair = await Promise.all(process.argv.slice(2).map(async prefix => {
    const url = pathToFileURL(resolve(prefix,"share/opencode-runtime/model/opencode-provider/adapter.mjs"));
    return (await import(url)).modelExport;
}));
const roots={slot:"model",module_id:"portable-route",contract_version:"v1"};
const fixture="synthetic-value-not-for-output";
const mask=name=>({provider:"opencode-go",[name]:fixture});
const hash=createHash("sha256");
const counts={accepted:0,invalid:0,getters:0,mutated:0};
function invoke(fn,binding,observed) {
    const config=binding.module_config;
    const trace=[];
    if(observed)binding={...binding,module_config:new Proxy(config,{
        get(target,key){trace.push(String(key));return Reflect.get(target,key);},
        ownKeys(target){trace.push("keys");return Reflect.ownKeys(target);},
    })};
    let out;
    try { out={manifest:fn(binding,{runtime:{},quota:()=>{ throw Error("unexpected quota"); }}).manifest}; }
    catch(e){out={error:[e.name,e.message]};}
    return {out,trace};
}
function run(config,wanted,extra={},observed=false,mutated=false) {
    const binding={...roots,...extra,module_config:config};
    const [a,b]=pair.map(fn=>invoke(fn,binding,observed));
    assert.deepEqual(a,b);
    const serial=JSON.stringify(b);
    assert.equal(serial,JSON.stringify(a));
    assert.equal(!!b.out.manifest,wanted,JSON.stringify(binding));
    assert(!serial.includes(fixture));
    hash.update(serial+"\n");
    if(wanted) {
        counts.accepted++;
        const m=b.out.manifest;
        const fields=m.config_schema.fields;
        assert.equal(m.module_id,binding.module_id);
        assert.equal(m.module_features.includes("model.quota.v1"),config.provider==="opencode-go");
        if(!mutated) {
            assert.deepEqual(fields.map(f=>f.key),["provider","api_key"]);
            assert.equal(fields[1].default,null);
            assert.equal(fields[1].value.secret,true);
            const custom=config.custom_route??/^opencode-custom(?:-\d+)?$/.test(binding.module_id);
            const fixed=!custom&&["opencode","opencode-go"].includes(config.provider);
            assert.equal(fields[0].value.type,fixed?"enum":"string");
            assert.equal(fields[0].default,fixed?config.provider:null);
        }
    } else {
        counts.invalid++;
        assert.deepEqual(b.out.error,["Error","Invalid OpenCode model configuration"]);
    }
    if(observed)counts.getters++;
    if(mutated)counts.mutated++;
}
const absent = Symbol();
const keys=["api_key","database_path","models_file","models_url","custom_route"];
const values = [absent,undefined,null,false,true,0,[],{},"","  ",fixture];
const ok=(k,x)=>x===absent||x===undefined||(k==="custom_route"?typeof x==="boolean":typeof x==="string"&&(k!=="api_key"||!!x.trim()));
for(const provider of ["opencode-go","opencode","other","  other  "]) {
    for(const module_id of ["opencode","opencode-custom","opencode-custom-0","opencode-custom-x","🌱"]) {
        for(const first of keys) for(const second of keys) if(first!==second) {
            for(const a of values) for(const b of values) {
                const config={provider};
                if(a!==absent) config[first]=a;
                if(b!==absent) config[second]=b;
                run(config,ok(first,a)&&ok(second,b),{module_id},true);
            }
        }
    }
}
for(const provider of [null,undefined,0,""," ","\uFEFF",{},[],false])run({provider},false,{},true);
for(const config of [null,0,undefined,false,[],{},42,"route"])run(config,false);
for(const name of ["constructor","__proto__","valueOf","toString","auth_file","api_Key","Provider","api_key ","x","🔐"])
    for(const x of values)run({provider:"other",[name]:x},false,{},true);
for(const module_id of [""," "," name","name ","*","x\x7f","a\0b",null,[],false])
    run({provider:"other"},false,{module_id},true);
for(const slot of ["tool","workflow","hook","context",undefined])run({provider:"other"},false,{slot},true);
for(const contract_version of ["v2", null, [], 1])run({provider:"other"},false,{contract_version},true);
// Deliberately non-JSON direct callers: preserve hidden and inherited option checks.
for(const k of keys) for(const x of values.slice(1)){
    run(Object.assign(Object.create({[k]:x}),{provider:"other"}),ok(k,x),{},true);
    run(Object.defineProperty({provider:"opencode"},k,{value:x}),ok(k,x),{},true);
}
// Editing a returned form must not become a way to reconfigure future validation.
// This does not change or promise immutability of the existing presentation objects.
for(const fn of pair) {
    const fields=fn({...roots,module_config:{provider:"other"}},{runtime:{}}).manifest.config_schema.fields;
    fields[0].key="replacement"; fields[1].key="mistyped";fields[1].value.type="boolean";
}
for(const name of ["replacement","mistyped","api_key","database_path","models_file","models_url"]) {
    run(mask(name),keys.includes(name),{},true,true);
    run({...mask(name),[name]:false},false,{},true,true);
}
console.log(JSON.stringify({...counts,sha256:hash.digest("hex")}));
