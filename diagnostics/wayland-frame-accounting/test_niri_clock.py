from wayland_pacing_report import niri_callback_timing,VERIFIED_CLOCK,reduce
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

class Clock(unittest.TestCase):
    def test_wrap_and_dispatch_burst(self):
        w = 1 << 32
        rows=[((w+20)*1_000_000,w-9),((w+21)*1_000_000,8),((w+40)*1_000_000,25)]
        r=niri_callback_timing(rows,60)
        self.assertEqual(r['compositor_sample_gaps_quantized']['p50_ms'],17)
        self.assertEqual(r['app_disposition_gaps']['p95_ms'],19)
        self.assertEqual(r['sample_to_app_age_quantized_not_presentation']['max_ms'],29)

    def test_refuses_external_other_epoch_corrupt_backward_or_old(self):
        for rows in ([(100_000_000,-1)],[(60_002_000_000,1)],[(100_000_000,101)],
                     [(100_000_000,99),(101_000_000,98)],[(100_000_000,1<<32)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                niri_callback_timing(rows,60)

    def test_does_not_infer_other_peer_or_fps(self):
        src = '''# gpui_wayland_pacing_v1 clock=CLOCK_MONOTONIC dropped=0 clock_misses=0
monotonic_ns,event,window,surface,callback,pending,detail
90000000,CallbackRequested,1,9,6,6,0
100000000,CallbackDoneAccepted,1,9,6,6,94
101000000,CallbackDoneOrphan,0,9,6,0,4294967295
120000000,CallbackDoneIgnored,1,9,6,0,111
200000000,CallbackRequested,1,9,6,6,0
'''
        with TemporaryDirectory() as d:
            p=Path(d)/'fixture.csv';p.write_text(src)
            r=reduce(p,90_000_000,200_000_000,(1,9),60)
            self.assertIsNone(r['wire_callback_clock_for_accepted_and_ignored'])
            self.assertIsNone(r['presentation_fps'])
            c=reduce(p,90_000_000,200_000_000,(1,9),60,VERIFIED_CLOCK)
            self.assertEqual(c['wire_callback_clock_for_accepted_and_ignored']['callbacks_of_selected_class'],2)
            self.assertEqual(c['wire_callback_clock_for_accepted_and_ignored']['compositor_sample_gaps_quantized']['max_ms'],17)
            self.assertIsNone(c['presentation_fps'])
            with self.assertRaises(ValueError):
                reduce(p,90_000_000,200_000_000,(1,9),60,'weston')

if __name__=='__main__':unittest.main()
