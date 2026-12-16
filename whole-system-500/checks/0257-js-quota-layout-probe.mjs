// Local package-shaped imports. The SDKs are inert, responses are synthetic.
import assert from "node:assert/strict";
import connections from "./model-connections.json" with { type: "json" };
const resetsAt="2026-12-01T00:00:00.000Z";
const meter=(percent,status="ok")=>({status,percent,resetsAt});
const good={usage:{rolling:meter(5),weekly:meter(101,"rate-limited"),monthly:meter(23)}};
const rule={ruleID:"r",scope:"each",per:"set",coverage:"all",models:[],vendors:[],shared:false,picked:true,
    limitDollars:10,spentDollars:7.5,resetsAt};
const model=(ruleID,providerID,modelID)=>({...rule,ruleID,per:"model",coverage:"models",models:[{providerID,modelID,name:"Label",spentDollars:3.5}]});
const primary=model("r","p","m"), overlap={...rule,ruleID:"r:p/m"};
const plus={...rule,ruleID:"r:p/n",scope:"combined"};
const cases=[
    [[],false],[[rule],false],[[plus,primary],false],[[primary,plus],false],
    [[primary,overlap],true],[[overlap,primary],true],
    [[plus,primary,overlap],true],[[model("r:p/m","q","n"),model("r","p","m:q/n")],true],
    [[primary,primary],false],[[{...rule,scope:"unknown"}],false],
    [[primary,overlap,{...rule,ruleID:"later",resetsAt:"bad"}],false],
    [[{...primary,models:[...model("r","p/q","r").models,...model("r","p","q/r").models]}],false],
    [null,false],[403,false],
];
const conn=connections.find(c=>c.id==="opencode-go");
assert.equal(conn.module_config.provider,"opencode-go");
let count=0, payload, usage=good;
globalThis.fetch=async url=>{
    count++;
    if(url.endsWith("/usage"))return Response.json(usage);
    if(url.endsWith("/current-budgets"))return payload===403?new Response(null,{status:403}):Response.json(payload);
    throw new Error("Unexpected fake request");
};
const normalized=s=>{assert(s.observed_at>0);return {...s,observed_at:1};};
for(const [name,version] of [["pi",""],["opencode",""],["opencode","-233"]]) {
    const source=side=>"./"+side+version+"/share/"+name+"-runtime/model/"+name+"-provider/adapter.mjs";
    const apis=[await import(source("before")),await import(source("after"))];
    const binding={slot:"model",contract_version:"v1",module_id:name==="pi"?"pi_codex":conn.module_id,
        module_config:name==="pi"?{implementation:"opencode-go"}:conn.module_config};
    const other={...binding,module_config:name==="pi"?{implementation:"openai-codex"}:{provider:"opencode"}};
    const invoke=adapter=>adapter.invoke("quota",null,{signal:new AbortController().signal});
    const next=api=>api.modelExport(structuredClone(binding));
    let regular=0,changed=0;
    for(const [rows,ambiguous] of cases){
        payload=rows;
        const adapters=apis.map(next),base=count;
        assert.deepEqual(adapters[0].manifest,adapters[1].manifest);
        assert(adapters[0].manifest.module_features.includes("model.quota.v1"));
        const [a,b]=await Promise.all(adapters.map(invoke));
        assert.equal(count-base,4);
        assert.equal(b.buckets[0].allowed,false);assert.equal(b.buckets[0].limit_reached,true);
        assert.deepEqual(b.buckets[0].windows.map(w=>w.id),["rolling","weekly","monthly"]);
        assert.doesNotMatch(JSON.stringify(b),/synthetic-.*fixture/);
        if(!ambiguous) {
            assert.equal(JSON.stringify(normalized(a)),JSON.stringify(normalized(b)));regular++;
        } else {
            assert(new Set(a.buckets.map(x=>x.id)).size<a.buckets.length);
            assert.deepEqual(b.buckets,[a.buckets[0]]);
            assert.deepEqual(b.notices,["Не удалось получить денежные бюджеты OpenCode. Invalid OpenCode budget rule"]);
            changed++;
        }
        if(rows?.[0]===plus&&rows.length===2)assert.deepEqual(b.buckets.map(v=>v.id),["opencode-go","budget:r:p/n","budget:r:p/m"]);
        const original=structuredClone(b);b.buckets[0].allowed=true;b.notices.push("bad");
        assert.deepEqual(await invoke(adapters[1]),original);assert.equal(count-base,4);
    }
    const prev=count;
    for(const api of apis){
        const unsupported=api.modelExport(other);
        assert(!unsupported.manifest.module_features.includes("model.quota.v1"));
        await assert.rejects(invoke(unsupported),/unsupported/i);
    }
    assert.equal(count,prev);
    usage={usage:{...good.usage,rolling:meter(-1)}};payload=[overlap,primary];
    for(const api of apis)await assert.rejects(invoke(next(api)),/Invalid OpenCode Go usage meter/);
    usage=good;
    console.log(JSON.stringify({name,version,regular,changed,cacheIsolation:cases.length,
        unsupportedNoRequests:2,invalidPrimaryRejected:2}));
}
console.log("synthetic response count:",count);
