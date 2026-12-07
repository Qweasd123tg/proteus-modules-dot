import unittest
from copy import deepcopy
from pathlib import Path

from accept import checked
from test_oracle import ROOT, SID, STAGED, STAMP, observation

BINARY = Path('/sealed/synthetic/desktop')
MANIFEST = {'backend': 'jsonl', 'release_stamp': STAMP}
BOOT = '99000000-0000-0000-0000-000000000003'


def example(i):
    a = observation(i, subreaper=True)
    a.update(boot_id=BOOT, supervisor_routes=['/shutdown'], desktop_routes=['/resume','/conversation'])
    s, ready, req, ack, mount, close, reap, ex = a['ordered']
    gui, helper, core = [{'pid': 101 + k, 'start_ticks': 1000 + 30*i + k} for k in range(3)]
    # Reuse numeric PIDs on next launch: start_ticks distinguishes incarnations.
    s.update(desktop=gui, helper=helper, core=core, desktop_physical_exe=str(BINARY),
             helper_physical_exe=str(BINARY), core_physical_exe=str(ROOT/'runtime/releases'/STAMP/'proteus'),
             helper_argv_tail=['--internal-owned-paired-supervisor','--internal-synthetic-paired-startup',str(ROOT)])
    ready['core'] = core
    close['desktop'] = ex['desktop'] = gui
    reap.update(core=core, helper=helper)
    origin = ready['origin']
    req['origin'] = ack['origin'] = origin
    get = dict(kind='conversation_request', origin=origin, method='GET', path='/conversation',
               authorized=True, query=[['session_dir', STAGED['selected']['dir']]])
    reply = dict(kind='conversation_ack', origin=origin, status=200,
                 body=dict(projection='conversation', schema_version=1,
                           source=dict(harness='proteus',session_id=SID,revision=STAGED['revision']),
                           conversation=dict(messages=deepcopy(STAGED['selected_history']),revision=STAGED['revision'])))
    a['ordered'][4:4] = [get, reply]
    a['ordered'][8:8] = [dict(kind='shutdown_request',origin=origin,method='POST',path='/shutdown',authorized=True),
                          dict(kind='shutdown_ack',origin=origin,status=200,reply=dict(type='response',ok=True,id=None))]
    reap.update(last_helper_frame='C',helper_exit_status=0,core_exit_status=0)
    for j, event in enumerate(a['ordered']):
        event['monotonic_ns'] = 100*i + j
    return a


class Checks(unittest.TestCase):
    def test_two_independently_observed_projections(self):
        self.assertTrue(checked(ROOT,BINARY,STAGED,MANIFEST,[example(0),example(1)])['cold_exact_uuid'])

    def test_falsifiers(self):
        for fault in ('missing-get','extra-arg','other-binary','missing-confirm','wrong-origin',
                      'extra-query','unauthed','wrong-uuid','stale-projection','other-history',
                      'unknown-route','same-helper','missing-subreap','reordered','different-boot','armed-helper','drained-only','helper-failed','lost-ack'):
            with self.subTest(fault=fault):
                runs = [example(0), example(1)]
                v = runs[1]
                s, _, _, _, get, reply, _, _, _, stopped, reap, _ = v['ordered']
                if fault=='missing-get': del v['ordered'][4:6]
                elif fault=='extra-arg': s['core_argv_redacted']+=['--other']
                elif fault=='other-binary': s['core_physical_exe']='/other'
                elif fault=='missing-confirm': s['core_argv_redacted'].remove('--workspace-confirmed-reads')
                elif fault=='wrong-origin': reply['origin'] += '/x'
                elif fault=='extra-query': get['query'] *= 2
                elif fault=='unauthed': get['authorized']=False
                elif fault=='wrong-uuid': reply['body']['source']['session_id']=BOOT
                elif fault=='stale-projection': reply['body']['source']['revision']+=1
                elif fault=='other-history': reply['body']['conversation']['messages']=[]
                elif fault=='unknown-route': v['desktop_routes']+=['/sessions']
                elif fault=='same-helper': s['helper']=reap['helper']=runs[0]['ordered'][0]['helper']
                elif fault=='missing-subreap': reap['wait_echild']=False
                elif fault=='reordered': reply['monotonic_ns']=get['monotonic_ns']-1
                elif fault=='different-boot': v['boot_id']=SID
                elif fault=='armed-helper': s['helper_argv_tail']+=['--write-once']
                elif fault=='drained-only': reap['last_helper_frame']='D'
                elif fault=='helper-failed': reap['helper_exit_status']=1
                elif fault=='lost-ack': stopped['reply']['ok']=False
                with self.assertRaises(RuntimeError):
                    checked(ROOT,BINARY,STAGED,MANIFEST,runs)


if __name__=='__main__':
    unittest.main(verbosity=2)
