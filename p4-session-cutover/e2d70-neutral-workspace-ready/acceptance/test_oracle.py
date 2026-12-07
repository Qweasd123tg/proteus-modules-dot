"""Sanity checks of the oracle only; no HTTP/Core process is started."""
import unittest
from oracle import Target, probe

WORKSPACE = "/disposable/work"
OLD = Target("/disposable/storage/1", "00000000-0000-0000-0000-000000000001")
MOVED = Target("/disposable/storage/2", "00000000-0000-0000-0000-000000000002")


class OracleChecks(unittest.TestCase):
    def run_case(self, order, *, wrong_accepted=False, writes_on_ready=False):
        calls = []
        revision = 0

        def request(route, data=None, *, authenticated=True, status=200):
            nonlocal revision
            calls.append((route, data))
            if not authenticated:
                self.assertEqual(status, 401)
                return {"ok": False}
            if route == "/bootstrap":
                if writes_on_ready:
                    revision += 1
                return {"session_dir": None, "cwd": WORKSPACE}
            if route == "/sessions":
                return [{"session_dir": x.path, "session_id": x.uuid} for x in (OLD, MOVED)]
            if route == "/resume":
                allowed = data["session_dir"] == OLD.path and (
                    data.get("expected_session_id") == OLD.uuid or wrong_accepted
                )
                return {"ok": allowed, "output": {"session_dir": OLD.path,
                        "workspace_path": WORKSPACE} if allowed else None}
            if route.startswith("/conversation?"):
                return {"source": {"session_id": OLD.uuid}}
            self.fail(f"unexpected route {route}")

        result = probe(request, lambda: (revision, "persisted-inventory"), WORKSPACE,
                       OLD, MOVED, order)
        self.assertTrue(result["ordinary_exact_uuid"])
        self.assertNotIn("/new", [route for route, _ in calls])

    def test_both_orders(self):
        for order in ((OLD, MOVED), (MOVED, OLD)):
            with self.subTest(order=order):
                self.run_case(order)

    def test_rejects_wrong_uuid_acceptance(self):
        with self.assertRaisesRegex(AssertionError, "foreign saved UUID"):
            self.run_case((OLD, MOVED), wrong_accepted=True)

    def test_rejects_ready_side_effects(self):
        with self.assertRaisesRegex(AssertionError, "readiness changed"):
            self.run_case((MOVED, OLD), writes_on_ready=True)


if __name__ == "__main__":
    unittest.main()
