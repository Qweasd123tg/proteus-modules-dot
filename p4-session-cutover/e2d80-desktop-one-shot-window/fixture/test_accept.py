import unittest
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlsplit

from accept import MARKER, HELPER, FLAG, complete, expected_send, receipt_check
from physical import checked_tap, prefix_sha, rebuild_old, receiver_fingerprint

ROOT = Path('/tmp/proteus-e2d56-TESTCASE')
DESKTOP = Path('/sealed/desktop')
CORE = ROOT/'runtime/releases/20261207T140100Z-2/proteus'
PROFILE = ROOT/'jsonl/config/profile.json'
WORK = ROOT/'jsonl/workspace'
REL = 'jsonl/config/sessions/probe/1'
ALIAS = str(ROOT/REL)
SID = '11111111-1111-1111-1111-111111111111'
WRONG = '22222222-2222-2222-2222-222222222222'
MANIFEST = {'backend': 'jsonl', 'release_stamp': CORE.parent.name,
            'write_target': {'alias_relative': REL,'session_id': SID}}
ORIGIN = 'http://127.0.0.1:23456'
ANSWER = 'Fake final answer.'
SEED = (b'{"labels": []}\n', b'{"labels": []}\n')
SEED_ROWS = [{'labels': []} for _ in SEED]
OLD_RECEIPT = {'current':{'history_revision':4,'session_seq':2}}
OLD = (OLD_RECEIPT, {'genesis': True}, [(1,'old',b'row1'),(2,'old2',b'row2')],
       [('old-open',), ('old-open2',)], [('fact',)], b'control\npin')


def row(i, role, value):
    return {'id': str(i), 'role': role,
            'parts': [{'part_id': str(i), 'scope':'conversation','payload':{'Text':{'text':value}}}]}


BEFORE = [row(0,'User','prior'),row(1,'Assistant','old answer')]
AFTER = BEFORE + [row(2,'User',MARKER),row(3,'Assistant',ANSWER)]
STAGED = {'selected': {'dir':ALIAS,'uuid':SID}, 'selected_history': BEFORE, 'revision': 4,
          'core_sha256': '1'*64,'worker_sha256':'2'*64,'manifest_sha256':'3'*64,
          'model_seed_count':len(SEED), 'receiver':{'seq':2,'fingerprint':receiver_fingerprint(OLD)},
          'e80':{'marker':MARKER,'fact_count':len(OLD[4]),'raw_control_hex':OLD[5].hex(),
                 'terminal':OLD_RECEIPT,'tap_prefix_sha256':prefix_sha(SEED,len(SEED))}}


def request(kind, route, payload=None, *, method='POST'):
    result = dict(kind=kind, origin=ORIGIN, method=method, path=urlsplit(route).path, authorized=True)
    result.update({('body' if method=='POST' else 'query'):payload})
    return result


def ack(kind, request_id, output=None):
    return dict(kind=kind, origin=ORIGIN, status=200, reply=dict(type='response',ok=True,id=request_id,output=output))


def mount(rid, view, revision):
    body = dict(projection='conversation',schema_version=1,
                source=dict(harness='proteus',session_id=SID,revision=revision),
                conversation=dict(revision=revision,messages=deepcopy(view)))
    return [request('resume_request','/resume',dict(id=rid,session_dir=ALIAS,expected_session_id=SID)),
            ack('resume_ack',rid,dict(workspace_path=str(WORK),session_dir=ALIAS)),
            request('conversation_request','/conversation',[['session_dir',ALIAS]],method='GET'),
            dict(kind='conversation_ack',origin=ORIGIN,status=200,body=body),
            dict(kind='mounted',actual_uuid=SID,actual_revision=revision,actual_history=deepcopy(view))]


def run(i):
    warm = i == 0
    gui, helper, core = [{'pid':101+n,'start_ticks':100+i*30+n} for n in range(3)]
    flags = [FLAG,str(ROOT)] + (['--write-once'] if warm else [])
    cmd = [str(CORE),'--config',str(PROFILE),'--cwd',str(WORK),'--workspace-only','--workspace-confirmed-reads']
    if warm:
        cmd += ['--workspace-confirmed-text-once',ALIAS,'--workspace-confirmed-text-uuid',SID]
    cmd += ['server','http','--host','127.0.0.1','--port','0','--token','<redacted>','--ready-stdout']
    scope = {'kind':'dedicated-subreaper','id':f'scope-{i}','owned_before_spawn':True,'no_unrelated_children':True}
    events = [
        dict(kind='spawn',desktop=gui,helper=helper,core=core,desktop_physical_exe=str(DESKTOP),
             helper_physical_exe=str(DESKTOP),core_physical_exe=str(CORE),
             desktop_argv_tail=flags,helper_argv_tail=[HELPER]+flags,
             core_argv_redacted=cmd,inherited_preferred_session=False,scope=scope,
             core_sha256=STAGED['core_sha256'],worker_sha256=STAGED['worker_sha256']),
        dict(kind='listener_ready',core=core,origin=ORIGIN),
        *mount('read-before' if warm else 'read-cold',BEFORE if warm else AFTER,4 if warm else 5),
    ]
    routes = ['/resume','/conversation']
    if warm:
        events += [
            dict(kind='ui_submit',desktop=gui,actual_uuid=SID,text=MARKER),
            request('send_request','/send',dict(id='send-once',session_dir=ALIAS,text=MARKER,images=[],
                                               options={'intent':None,'permission_mode':None})),
            ack('send_ack','send-once',dict(text=ANSWER,metadata=None)),
            *mount('read-after',AFTER,5)]
        routes += ['/send','/resume','/conversation']
    events += [
        dict(kind='close',desktop=gui),
        request('shutdown_request','/shutdown',{}), ack('shutdown_ack',None),
        dict(kind='tree_reaped',core=core,helper=helper,scope_id=scope['id'],wait_echild=True,
             last_helper_frame='C',helper_exit_status=0,core_exit_status=0,supervisor_waited_original_child=True,
             normal_stop_without_signal=True,pilot_lock_reacquired_after_reap=True,no_live_descendants=True),
        dict(kind='process_exit',desktop=gui,status=0)]
    for j, e in enumerate(events):
        e['monotonic_ns'] = i*100+j
    return {'ordered':events,'boot_id':WRONG,'after_previous_reaped':not warm,'desktop_routes':routes,
            'supervisor_routes':['/shutdown'],'fixture_manifest_sha256':STAGED['manifest_sha256']}


class Checks(unittest.TestCase):
    def test_positive(self):
        self.assertEqual(complete(ROOT,DESKTOP,STAGED,MANIFEST,{'runs':[run(0),run(1)]}),AFTER)

    def test_send_mount_and_cold_falsifiers(self):
        for owner, index, key, val in [
            (0,0,'core_sha256','bad'),(0,7,'actual_uuid',WRONG),(0,7,'text','edited'),
            (0,8,'body',{}),(0,9,'reply',dict(type='response',ok=False,id='send-once')),
            (0,11,'sha','unused'),(0,14,'actual_history',BEFORE),(0,-2,'last_helper_frame','D'),
            (0,-2,'pilot_lock_reacquired_after_reap',False),(1,0,'desktop_argv_tail',[FLAG,str(ROOT),'--write-once']),
            (1,0,'helper_argv_tail',[HELPER,FLAG,str(ROOT),'--write-once']),
            (1,0,'core_argv_redacted',['--workspace-confirmed-text-once']),
            (1,2,'body',dict(id='read-cold',session_dir=ALIAS,expected_session_id=WRONG)),
            (1,6,'actual_revision',4),(1,-3,'reply',{}),(1,-1,'monotonic_ns',0),
        ]:
            with self.subTest(key=key, owner=owner):
                runs = [run(0),run(1)]
                event = runs[owner]['ordered'][index]
                if key == 'sha':
                    event['reply']['id']='read-before'
                else:
                    event[key] = val
                with self.assertRaises((RuntimeError, KeyError)):
                    complete(ROOT,DESKTOP,STAGED,MANIFEST,{'runs':runs})

    def test_send_disables_overrides(self):
        it = run(0)['ordered']
        req, rep = it[8], it[9]
        self.assertEqual(expected_send(req,rep,ORIGIN,ALIAS),('send-once',ANSWER))
        default = req['body']['options'].copy()
        for bad in ({**default,'intent':'alternate'}, {**default,'permission_mode':'FullAccess'},
                    {}, None, {**default,'unknown':None}):
            with self.subTest(options=bad), self.assertRaises(RuntimeError):
                req['body']['options'] = bad
                expected_send(req,rep,ORIGIN,ALIAS)

    def test_physical_frame_seal_and_unchanged_prefix(self):
        lines = (*SEED,b'{"labels": ["e80-desktop-selected-once"]}\n')
        rows = [*SEED_ROWS,{'labels':[MARKER]}]
        pin = STAGED['e80']['tap_prefix_sha256']
        checked_tap(lines,rows,len(SEED),pin,1)
        for bad in [[], SEED_ROWS, rows + [{'labels':[MARKER]}], SEED_ROWS + [{'labels':[]}]]:
            with self.assertRaises(RuntimeError):
                checked_tap(lines,bad,len(SEED),pin,1)
        with self.assertRaises(RuntimeError):
            checked_tap((b'fake',*lines[1:]),rows,len(SEED),pin,1)
        current = ({'current':{'history_revision':5,'session_seq':3}},OLD[1],OLD[2]+[(3,'new',b'new')],
                   OLD[3]+[('new-open',)], OLD[4]+[('new-fact',)], b'advanced Control')
        self.assertEqual(rebuild_old(STAGED,STAGED['e80'],current),OLD)
        with self.assertRaises(RuntimeError):
            rebuild_old(STAGED,STAGED['e80'],current[:2]+(current[2][1:],)+current[3:])

    def test_physical_warm_equals_cold(self):
        before = dict(receiver=STAGED['receiver']['fingerprint'],model=STAGED['e80']['tap_prefix_sha256'],
                      terminal=OLD_RECEIPT,rows=BEFORE,model_calls=len(SEED))
        settled = dict(receiver='after',model='after',terminal={'new':True},rows=AFTER,model_calls=len(SEED)+1)
        warm,cold = run(0),run(1)
        # Test synthetic clocks start at ns=0, so offset these sample times.
        for owner in (warm,cold):
            for e in owner['ordered']:
                e['monotonic_ns'] += 20
        def snapshot(ns,data):
            return dict(boot_id=WRONG,monotonic_ns=ns,data=data)
        record = dict(runs=[warm,cold],before_disk=snapshot(1,before),
                      after_warm_disk=snapshot(100,settled),after_cold_disk=snapshot(200,settled))
        receipt_check(record,STAGED,settled)
        for bad in (snapshot(200,{}), snapshot(100,settled)):
            with self.assertRaises(RuntimeError):
                receipt_check({**record,'after_cold_disk':bad},STAGED,settled)


if __name__ == '__main__':
    unittest.main(verbosity=2)
