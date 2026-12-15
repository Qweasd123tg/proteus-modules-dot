"""Attribute TPS's optional duplicate popup frame to the async usage reply."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import queue

from wire import MODELS, Worker, encode, listener, popup

EMPTY = ("fixture", "/empty-metrics")
LABEL = "Последний · — TPS"
NOTE = "Появится после завершённого запроса выбранной модели."


def forced(binary, close):
    with listener() as server:
        worker = Worker(binary, server)
        try:
            worker.snapshot(EMPTY, MODELS[0])
            worker.render(EMPTY, "popup", "popup")
            server.expect("/usage/latest", EMPTY, MODELS[0]).reply({"requests":[]})
            average = server.expect("/usage", EMPTY)
            first = worker.keep("before-average", "popup", popup(LABEL, NOTE))
            # The first frame is already published. Whether the asynchronous
            # completion may draw a second frame is controlled explicitly.
            if close:
                worker.send("close", view="popup")
                worker.render(EMPTY, "fence", "preview")
                worker.keep("close-received", "fence", lambda x: x["type"] == "view")
            average.reply({"requests":[]})
            if not close:
                second = worker.keep("after-average", "popup", popup(LABEL, NOTE))
                assert first == second
                records = [line for line in worker.selected.splitlines()
                           if b'"view":"popup"' in line]
                assert len(records) == 2 and records[0] == records[1]
            server.quiet(.12)
            try:
                extra, _ = worker.queue.get(timeout=.12)
            except queue.Empty:
                pass
            else:
                raise AssertionError(("unexpected frame after deliberate order", close, extra))
            return bytes(worker.selected) + encode({"http":server.requests})
        finally:
            for gate in server.gates:
                gate.ready.set()
            worker.finish()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before", type=lambda p: Path(p).resolve())
    ap.add_argument("after", type=lambda p: Path(p).resolve())
    ap.add_argument("--repeat", type=int, default=8)
    args = ap.parse_args()
    for close in (False, True):
        bins = [args.before, args.after] * args.repeat
        with ThreadPoolExecutor(max_workers=4) as pool:
            outputs = list(pool.map(lambda exe: forced(exe, close), bins))
        assert all(x == outputs[0] for x in outputs)
        print(f"close_before_reply={close} identical={len(outputs)} "
              f"popup_frames={1 if close else 2} sha256={hashlib.sha256(outputs[0]).hexdigest()}")


if __name__ == "__main__":
    main()
