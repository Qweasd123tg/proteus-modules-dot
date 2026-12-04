import tempfile
import unittest
from pathlib import Path

from test_routes import HEADER, row
from wayland_pacing_report import DESKTOP_141, DESKTOP_3F9, reduce


class ProducerPins(unittest.TestCase):
    def test_identical_producer_contracts_not_identical_performance(self):
        for pin in (DESKTOP_141, DESKTOP_3F9):
            with self.subTest(pin=pin), tempfile.TemporaryDirectory() as d:
                path = Path(d) / 'capture.csv'
                path.write_text(HEADER + row(50, 'CallbackRequested')
                                + row(110, 'ScrollSurfaceSubmitted') + row(111, 'RendererSucceeded')
                                + row(120, 'ScrollSurfaceFullFrame') + row(121, 'RendererRejected')
                                + row(130, 'RendererSucceeded') + row(250, 'LocalPingAccepted'))
                report = reduce(path, 100, 200, (1, 9), 144, renderer_contract=pin)
                route = report['renderer_route_not_presentation']
                self.assertEqual(route['producer_contract_asserted'], pin)
                self.assertEqual(route['within_gesture_terminal_results'], {'child': 1, 'full': 1, 'rejected': 1})
                self.assertIsNone(report['presentation_fps'])
                path.write_text(HEADER + row(50, 'CallbackRequested') + row(111, 'ScrollSurfaceSubmitted')
                                + row(112, 'RendererSucceeded', pending=18) + row(250, 'LocalPingAccepted'))
                with self.assertRaisesRegex(ValueError, 'missing renderer result'):
                    reduce(path, 100, 200, (1, 9), 144, renderer_contract=pin)

    def test_no_implicit_latest_pin(self):
        for pin in ('latest', 'desktop-main', 'desktop-1415797', ''):
            with self.subTest(pin=pin), self.assertRaisesRegex(ValueError, 'unsupported renderer event contract'):
                reduce(None, 100, 200, (1, 9), 144, renderer_contract=pin)
