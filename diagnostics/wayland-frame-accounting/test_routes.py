import tempfile, unittest
from pathlib import Path
from wayland_pacing_report import reduce, DESKTOP_3F9

HEADER = '# gpui_wayland_pacing_v1 clock=CLOCK_MONOTONIC dropped=0 clock_misses=0\nmonotonic_ns,event,window,surface,callback,pending,detail\n'
def row(t, event, pending=17, detail=0, win=1, surface=9):
    return f'{t},{event},{win},{surface},0,{pending},{detail}\n'

class Routes(unittest.TestCase):
    def read(self, rows, contract=DESKTOP_3F9,header=HEADER):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'pacing.csv'
            p.write_text(header+row(1,'LocalPingAccepted')+''.join(rows)+row(300,'LocalPingAccepted'))
            return reduce(p,100,200,(1,9),120,renderer_contract=contract)

    def test_mix(self):
        r=self.read([row(103,'ScrollSurfaceFullFrame'),row(108,'RendererSucceeded',detail=7),
                     row(111,'ScrollSurfaceSubmitted'),row(112,'RendererSucceeded',win=2),
                     row(113,'RendererSucceeded',detail=3),
                     row(140,'RendererSucceeded',detail=10), # no eligible candidate
                     row(150,'ScrollSurfaceFullFrame'),row(160,'RendererRejected',detail=12),
                     row(166,'EmptyRetryCommit'),row(173,'CallbackDoneAccepted')])
        a=r['renderer_route_not_presentation']
        self.assertEqual(a['child_over_qualified_successful_submissions'],[1,3])
        self.assertEqual(a['within_gesture_terminal_results'],{'child':1,'full':2,'rejected':1})
        self.assertIsNone(r['presentation_fps'])

    def test_boundaries(self):
        r=self.read([row(99,'ScrollSurfaceSubmitted'),row(100,'RendererSucceeded'),
                     row(102,'RendererSucceeded',detail=4),row(194,'ScrollSurfaceSubmitted'),
                     row(200,'RendererSucceeded')])
        a=r['renderer_route_not_presentation']
        self.assertEqual(a['child_over_qualified_successful_submissions'],[0,0])
        self.assertEqual(a['within_gesture_terminal_results'],{'left_boundary_ambiguous':2})

    def test_refuse_impossible_or_incomplete_pairs(self):
        for tail in ([row(101,'ScrollSurfaceSubmitted'),row(102,'RendererRejected')],
                     [row(101,'ScrollSurfaceSubmitted'),row(103,'RendererSucceeded',pending=18)],
                     [row(101,'ScrollSurfaceSubmitted'),row(103,'ScrollSurfaceFullFrame')],
                     [row(101,'ScrollSurfaceSubmitted'),row(103,'CallbackRequested')],
                     [row(299,'ScrollSurfaceSubmitted')]):
            with self.subTest(tail=tail), self.assertRaises(ValueError): self.read(tail)
    def test_prequalified_producer_required(self):
        r=self.read([row(150,'RendererSucceeded')],contract=None)
        self.assertIsNone(r['renderer_route_not_presentation'])
        self.assertIsNone(r['presentation_fps'])
    def test_scope(self):
        r=self.read([row(110,'ScrollSurfaceSubmitted',surface=19),
                     row(111,'RendererSucceeded',win=3),row(112,'RendererSucceeded')])
        self.assertEqual(r['renderer_route_not_presentation']['child_over_qualified_successful_submissions'],[0,1])
    def test_loss_and_clock_errors(self):
        for h in [HEADER.replace('dropped=0','dropped=1'),HEADER.replace('clock_misses=0','clock_misses=1')]:
            with self.subTest(h=h), self.assertRaises(ValueError): self.read([row(110,'RendererSucceeded')],header=h)
