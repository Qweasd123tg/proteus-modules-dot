from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from wayland_pacing_report import reduce

BASE = '''# gpui_wayland_pacing_v1 clock=CLOCK_MONOTONIC dropped=0 clock_misses=0
monotonic_ns,event,window,surface,callback,pending,detail
90000000,CallbackRequested,1,9,6,6,0
100000000,CallbackDoneAccepted,1,9,6,6,5
101000000,RendererSucceeded,1,9,6,6,2000000
110000000,CallbackDoneOrphan,0,9,6,0,5
111000000,RendererSucceeded,2,9,6,6,200000
115000000,EmptyRetryCommit,1,9,6,6,0
150000000,CallbackDoneAccepted,1,9,6,6,54
153000000,RendererSucceeded,1,9,6,6,3000000
165000000,RendererRejected,1,9,6,6,1000000
180000000,CallbackDoneAccepted,1,9,6,6,84
'''

class Test(unittest.TestCase):
    def run_reduce(self, data=BASE, scope=(1,9), end=180000000):
        with TemporaryDirectory() as d:
            p=Path(d)/'t.csv'
            p.write_text(data)
            return reduce(p,100000000,end,scope,60)

    def test_scope_and_budget(self):
        r=self.run_reduce()
        self.assertEqual(r['counts'],{'CallbackDoneAccepted':2,'EmptyRetryCommit':1,
                                    'RendererSucceeded':2,'RendererRejected':1})
        self.assertEqual(r['unassigned_or_other_scope_event_counts'],{'0/9':1,'2/9':1})
        self.assertEqual(r['gaps_within_event_series_not_present_intervals']['CallbackDoneAccepted'],
                        {'samples':1,'p50_ms':50.,'p95_ms':50.,'max_ms':50.,
                         'over_one_refresh_budget':1,'over_two_refresh_budgets':1})
        self.assertEqual(r['client_renderer_duration_either_route_not_gpu_time']['RendererSucceeded']['samples'],1)
        self.assertIsNone(r['presentation_fps'])

    def test_refusals(self):
        for blob in (BASE.replace('dropped=0','dropped=1'),
                     BASE.replace('clock_misses=0','clock_misses=1'),
                     BASE.replace('CLOCK_MONOTONIC','NOT_MONOTONIC'),
                     BASE.replace('165000000','130000000'),
                     BASE.replace(',6,6,84',',6'),
                     BASE[:-1]):
            with self.subTest(blob=blob[-80:]), self.assertRaises(ValueError):
                self.run_reduce(blob)

    def test_missing_scope_or_bracket(self):
        for k in ({'scope':(1,8)}, {'end':180000001}, {'scope':(0,9)}):
            with self.assertRaises(ValueError):
                self.run_reduce(**k)

if __name__=='__main__':
    unittest.main()
