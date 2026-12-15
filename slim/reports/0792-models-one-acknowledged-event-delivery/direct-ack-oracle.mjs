import assert from 'node:assert/strict';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

// These are the old adapter's steps, not a new alternative state machine.
function reference(hostCall) {
  let count = 0;
  return {
    get count() { return count; },
    async emit(event) {
      await hostCall('host.model.emit',{sequence:count,event});
      count++;
    },
  };
}
const make = reference;
const [path, mode] = process.argv.slice(2);
const { modelEventDelivery } = await import(pathToFileURL(resolve(path)));
const brief = [];
const event = { TextDelta:{message_id:'id',text:'data'} };
for (const producer of [make,modelEventDelivery]) {
  const frames=[];
  for (const kind of ['scalar','empty','promise','thenable','reject','throw','abort','pending','independent']) {
    const pending=new Map();
    const values=new Map();
    const rows=[];
    const ctrl=new AbortController();
    const failure=Error('fixture-refusal');
    const arm=(name,value)=>values.set(name,value);
    const build=name=>producer((method,args)=>{
      assert.equal(method,'host.model.emit'); assert.strictEqual(args.event,event);
      rows.push([name,args.sequence,method]);
      const value=values.get(name);
      if (value==='throw') throw failure;
      if (value==='reject') return Promise.reject(failure);
      if (value==='abort') return new Promise((_,reject)=>ctrl.signal.addEventListener('abort',()=>reject(ctrl.signal.reason),{once:true}));
      if (value==='pending') return new Promise((accept,reject)=>pending.set(name,{accept,reject}));
      if (value==='thenable') return {then(accept){accept({fixture:true});}};
      return value;
    });
    const a=build('A'), b=build('B');
    assert.deepEqual([a.count,b.count],[0,0]);
    if(kind==='independent') {
      arm('A','pending');arm('B','pending');
      const moving=a.emit(event), other=b.emit(event);
      assert.deepEqual([a.count,b.count],[0,0]);
      pending.get('B').accept(null);await other;
      assert.deepEqual([a.count,b.count],[0,1]);
      pending.get('A').reject(failure);await assert.rejects(moving,e=>e===failure);
      assert.deepEqual([a.count,b.count],[0,1]);
    } else {
      arm('A',kind==='scalar'?13:kind==='empty'?undefined:kind==='promise'?Promise.resolve(null):kind);
      const work=a.emit(event);
      assert.equal(a.count,0);
      if (kind==='abort') ctrl.abort(failure);
      if (kind==='pending') pending.get('A').accept(null);
      if (['abort','throw','reject'].includes(kind)) {
        await assert.rejects(work,e=>e===failure);
        assert.equal(a.count,0);
      } else {
        await work;
        assert.equal(a.count,1);
      }
    }
    const a0=a.count;
    arm('A',null);await a.emit(event);
    assert.equal(a.count,a0+1);
    const outbound=rows.filter(x=>x[0]==='A');
    assert.deepEqual(outbound.map(x=>x[1]),[0,a0]);
    frames.push([kind,rows,a.count,b.count]);
  }
  brief.push(frames);
}
assert.deepEqual(...brief);
console.log(path,mode||'fixed',brief[0].length,JSON.stringify(brief[0]));
