"""Fake observation streams used only to falsify the parser; no native evidence."""
import json
from copy import deepcopy

import unittest

from assemble import (PREFIX, LINE_LIMIT, assemble, parse_app, pin_rows, pin_text, visible)
from test_accept import (AFTER, BEFORE, DESKTOP, MANIFEST, OLD_RECEIPT, ROOT, STAGED, run)

WIN = 'a1000000-0000-0000-0000-000000000001'
MAN = {**MANIFEST, 'logical_window':WIN}


def frame_list(source):
    return b''.join(PREFIX+json.dumps(e,ensure_ascii=True,separators=(',',':')).encode()+b'\n' for e in source)


def event_no(sequence,t,kind,payload):
    return {'version':1,'sequence':sequence,'monotonic_ns':t,'kind':kind,'payload':payload}


def fixture(which):
    native = run(which)
    ev = native['ordered']
    for e in ev: e['monotonic_ns'] = 1000 + 10*e['monotonic_ns']
    born,ready,*_ = ev
    close,stop,stop_ack,reaped,exited = ev[-5:]
    helper = born['helper']['pid']
    stamp = native['fixture_manifest_sha256']
    obs = []
    def emit(t,kind,payload):
        obs.append(event_no(len(obs)+1,t,kind,payload))
    emit(born['monotonic_ns']-1,'trace_started',
         {'logical_window':WIN,'fixture_manifest_sha256':stamp,
          'pass':'write_once' if which==0 else 'confirm_only'})
    previous = None
    for e in ev[:-1]:
        kind = e['kind']
        t = e['monotonic_ns']
        obj = {k:v for k,v in e.items() if k not in ('kind','monotonic_ns')}
        if kind == 'spawn': obj={'helper_pid':helper}
        elif kind == 'listener_ready': obj={'helper_pid':helper,'origin':obj['origin']}
        elif kind == 'resume_ack':
            obj['reply'] = {**obj['reply'],'error':None}
        elif kind == 'send_ack':
            obj['reply'] = {**obj['reply'],'error':None,'output':pin_text(obj['reply']['output']['text'])}
        elif kind == 'conversation_ack':
            dto = obj['body']
            src = dto['source']
            previous = dto['conversation']['messages']
            obj = {k:obj[k] for k in ('origin','status')} | dict(schema_version=dto['schema_version'],
                  projection=dto['projection'],harness=src['harness'],session_id=src['session_id'],
                  source_revision=src['revision'],conversation_revision=dto['conversation']['revision'],
                  canonical_rows_sha256=pin_rows(previous))
        elif kind == 'mounted':
            assert previous is not None
            kind = 'rendered_projection'
            obj = dict(logical_window=WIN,session_id=obj['actual_uuid'],revision=obj['actual_revision'],
                       rows=visible(obj['actual_history']), canonical_rows_sha256=pin_rows(previous))
        elif kind == 'ui_submit':
            obj = dict(logical_window=WIN,session_id=obj['actual_uuid'],revision=STAGED['revision'],text=obj['text'])
        elif kind == 'close': obj={'logical_window':WIN}
        elif kind == 'shutdown_request': obj={**obj,'helper_pid':helper}
        elif kind == 'shutdown_ack': obj={**obj,'helper_pid':helper}; obj['reply'].pop('output',None)
        elif kind == 'tree_reaped':
            obj={'helper_pid':helper,'helper_exit_status':0,'last_helper_frame':'C','wait_echild':True,'shutdown_ack':True}
        emit(t,kind,obj)
    emit(exited['monotonic_ns']-1,'trace_finished',{})
    def strip(e): return {k:v for k,v in e.items() if k!='kind'}
    return obs, dict(boot_id=native['boot_id'],fixture_manifest_sha256=stamp,
                    after_previous_reaped=bool(which),listener_origin=ready['origin'],
                    spawn={**strip(born),'monotonic_ns':ready['monotonic_ns']+2},
                    reap={**strip(reaped),'monotonic_ns':reaped['monotonic_ns']+2},process_exit=strip(exited))


def examples():
    both = [fixture(i) for i in range(2)]
    before = dict(receiver=STAGED['receiver']['fingerprint'],model=STAGED['e80']['tap_prefix_sha256'],
                  terminal=OLD_RECEIPT,rows=BEFORE,model_calls=STAGED['model_seed_count'])
    settled = dict(receiver='final proof',model='final model',terminal={'new':True},rows=deepcopy(AFTER),
                   model_calls=STAGED['model_seed_count']+1)
    warm, cold = [h for _,h in both]
    def snap(host,t,data): return {'boot_id':host['boot_id'],'monotonic_ns':t,'data':deepcopy(data)}
    host = dict(runs=[warm,cold],before_disk=snap(warm,995,before),
                after_warm_disk=snap(warm,1500,settled),after_cold_disk=snap(cold,2400,settled))
    return [x for x,_ in both],host,settled


class Ingress(unittest.TestCase):
    def test_one_minimal_incomplete_stream_not_admission(self):
        s=frame_list([event_no(1,10,'spawn',{'helper_pid':12})])
        self.assertEqual(parse_app(s)[0]['kind'],'spawn')

    def test_bad_framing(self):
        e=event_no(1,10,'listener_ready',{'helper_pid':42,'origin':'http://127.0.0.1:40000'})
        good=frame_list([e])
        self.assertEqual(len(parse_app(good)),1)
        for raw in (good[:-1],b'unknown stderr\n'+good,good+good,b'\xff\n',good.replace(b'\"version\":1',b'\"version\":1,\"version\":1'),
                    good.replace(b'40000',b'65536'),good.replace(b'127.0.0.1',b'localhost'),
                    good.replace(b'40000',b'040000'),good.replace(b'10,\"kind\"',b'10.0,\"kind\"'),
                    good.replace(b'42',b'['*80+b'1'+b']'*80),
                    good+b'\r\n',PREFIX+b'x'*LINE_LIMIT+b'\n',b'' ):
            with self.subTest(raw=raw[:96]),self.assertRaises(RuntimeError): parse_app(raw)


class Connector(unittest.TestCase):
    def check(self, captures, host, physical):
        return assemble(ROOT,DESKTOP,deepcopy(STAGED),MAN,
                        [parse_app(frame_list(s)) for s in captures],host,physical)

    def test_closed_warm_cold_trace(self):
        traces,host,physical=examples()
        normalized=self.check(traces,host,physical)
        self.assertEqual(normalized['runs'][1]['ordered'][6]['actual_history'],AFTER)
        self.assertFalse('gui_frame_observed' in normalized['runs'][0])
        self.assertEqual(normalized['runs'][0]['ordered'][0]['monotonic_ns'],1000)

    def test_deny_missing_or_conflicting_evidence(self):
        for fault in ('terminal-missing','trace-aborted','warm-mutated','clock-rewind','ephemeral-owner',
                      'scope-not-witnessed','archive-shifted','final-physical-mismatch','wrong-view-hash',
                      'false-mounted-prefix','missing-render','ack-text-changed','unrelated-click',
                      'false-listener','secret-field','incomplete-argv-proof'):
            with self.subTest(fault=fault):
                a,h,p=examples()
                if fault=='terminal-missing': a[0].pop()
                elif fault=='trace-aborted': a[0][-1]['kind']='trace_invalid'
                elif fault=='warm-mutated': a[0][0]['payload']['pass']='confirm_only'
                elif fault=='clock-rewind': a[0][2]['monotonic_ns']=a[0][1]['monotonic_ns']
                elif fault=='ephemeral-owner': h['runs'][1]['spawn']['core']=h['runs'][0]['spawn']['core']
                elif fault=='scope-not-witnessed': h['runs'][1]['reap'].pop('no_live_descendants')
                elif fault=='archive-shifted': h['after_warm_disk']['monotonic_ns']=3000
                elif fault=='final-physical-mismatch': p['model']='wrong'
                elif fault=='wrong-view-hash': a[0][6]['payload']['canonical_rows_sha256']='0'*64
                elif fault=='false-mounted-prefix': a[0][7]['payload']['rows'][0]['text_sha256']='0'*64
                elif fault=='missing-render': a[0][7]['kind']='close'; a[0][7]['payload']={'logical_window':WIN}
                elif fault=='ack-text-changed': a[0][10]['payload']['reply']['output']['text_sha256']='0'*64
                elif fault=='unrelated-click': a[0][8]['payload']['logical_window']='elsewhere'
                elif fault=='false-listener': h['runs'][0]['listener_origin']='http://127.0.0.1:4321'
                elif fault=='secret-field': a[0][4]['payload']['authorization']='must not be accepted'
                elif fault=='incomplete-argv-proof': h['runs'][0]['spawn'].pop('core_argv_redacted')
                with self.assertRaises((RuntimeError,KeyError)): self.check(a,h,p)


if __name__=='__main__':
    unittest.main(verbosity=2)
