#!/usr/bin/env python3
"""Offline validator for the isolated detached-catalog benchmark trace."""
import argparse
import copy
from hashlib import sha256
import json
from pathlib import Path
import re

PRESENT = "wp_presentation_feedback.presented"
SCHEMA = "proteus-detached-catalog-v1"
PHASES = ("baseline_ready", "detach_requested", "detached_mounted",
          "refresh_requested", "refresh_applied", "close_requested",
          "detached_released", "completed")
SURFACES = ("source", "detached")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ns(value, label):
    require(type(value) is int and value >= 0, f"invalid {label}")
    return value


def sha(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def analyze(trace):
    meta = trace["meta"]
    require(meta["schema"] == SCHEMA, "unsupported schema")
    require(meta["kind"] in ("synthetic", "native-receipt"), "invalid input kind")
    require(meta["variant"] in ("baseline", "wave78"), "invalid build variant")
    require(sha(meta["binary_sha256"]), "missing binary digest")
    require(meta["rows_before"] == meta["rows_applied"] == 50_000,
            "need exactly 50k catalogue summaries")
    require(sha(meta["before_payload_sha256"]) and
            meta["before_payload_sha256"] == meta["after_payload_sha256"],
            "not one equivalent catalogue refresh")
    require(meta["refresh_accepted_count"] == 1, "refresh not applied exactly once")
    require(meta["refresh_window"] == "source", "unexpected refresh target")
    require(meta["clock"] == "CLOCK_MONOTONIC", "unmapped presentation clock")
    require(meta["source_tree_only"] is True, "nonisolated process sample")
    require(meta["controlled_repaint"] is True, "gaps would mix idle and rendering")
    require(meta["source_released"] is False and meta["detached_rehost_count"] == 1,
            "wrong window lifecycle")
    require(meta["view_preserved"] is True and meta["pin_preserved"] is True,
            "detachment parity failed")

    p = {mark: ns(trace["marks"][mark], mark) for mark in PHASES}
    order = list(p.values())
    require(all(a < b for a, b in zip(order, order[1:])), "invalid phase order")
    origin, end = order[0], order[-1]
    require(type(meta["sample_interval_ns"]) is int and
            0 < meta["sample_interval_ns"] <= 25_000_000, "sampling too slow")
    samples = trace["pss_samples"]
    require(isinstance(samples, list) and len(samples) >= 3, "missing memory samples")
    sample_times = [ns(s["ns"], "PSS timestamp") for s in samples]
    require(origin <= sample_times[0] <= origin + 50_000_000 and
            end - 50_000_000 <= sample_times[-1] <= end, "memory coverage endpoints")
    require(all(0 < b - a <= 50_000_000 for a, b in zip(sample_times, sample_times[1:])),
            "gap in memory samples exceeds 50 ms")
    for s in samples:
        require(s["complete"] is True and s["scope"] == "native-process-tree",
                "missing or foreign process in memory sample")
        ns(s["pss_kib"], "PSS")
        ns(s["swap_pss_kib"], "SwapPss")
        require(ns(s["process_count"], "process count") > 0, "empty memory sample")

    per_window = {surface: [] for surface in SURFACES}
    submitted = {surface: [] for surface in SURFACES}
    discarded = {surface: 0 for surface in SURFACES}
    seen_commits = set()
    for frame in trace["feedback"]:
        surface = frame["window"]
        require(surface in SURFACES, "unknown surface")
        key = (surface, ns(frame["commit"], "commit id"))
        require(key not in seen_commits, "duplicate feedback for one commit")
        seen_commits.add(key)
        ts = ns(frame["ns"], "presentation timestamp")
        require(origin <= ts <= end, "feedback outside sample window")
        submitted_at = ns(frame["commit_ns"], "commit timestamp")
        require(origin <= submitted_at <= ts, "invalid commit/presentation ordering")
        if frame["source"] == PRESENT:
            per_window[surface].append(ts)
            submitted[surface].append((ts, submitted_at))
        elif frame["source"] == "wp_presentation_feedback.discarded":
            discarded[surface] += 1
        else:
            raise ValueError("callback/renderer/screenshot is not presentation feedback")
    for surface, times in per_window.items():
        times.sort()
        # Coalesced surfaces may share one presentation timestamp. Compute
        # intervals between actual consecutive physical presentation times.
        per_window[surface] = sorted(set(times))

    def first(window, start, until):
        times = [t for t,commit in submitted[window] if start <= commit <= t <= until]
        require(times, f"no {window} post-boundary commit presented in requested phase")
        return min(times)

    def max_gap(window, start, stop):
        times = per_window[window]
        start_previous = [t for t in times if t < start]
        end_following = [t for t in times if t >= stop]
        require(start_previous and end_following, f"unbracketed frames for {window}")
        interval = [t for t in times if start_previous[-1] <= t <= end_following[0]]
        return max(b-a for a,b in zip(interval, interval[1:]))

    detach_present = first("detached", p["detached_mounted"], p["refresh_requested"])
    refresh_present = first("source", p["refresh_applied"], p["close_requested"])
    close_present = first("source", p["detached_released"], end)
    phases = {
        "detach": (p["detach_requested"], detach_present, ("source",)),
        "refresh": (p["refresh_requested"], refresh_present, SURFACES),
        "close": (p["close_requested"], close_present, ("source",)),
    }
    def ms(number): return number / 1_000_000
    def metrics(start, stop, windows):
        data = [s for s in samples if start <= s["ns"] <= stop]
        require(data, "missing simultaneous memory sample in phase")
        return {"first_present_ms": ms(stop-start),
                "worst_present_gap_ms": {w: ms(max_gap(w, start, stop)) for w in windows},
                "sampled_peak_pss_kib": max(s["pss_kib"] for s in data),
                "memory_sample_count": len(data)}
    return {"kind": meta["kind"], "variant": meta["variant"],
            "attestation": "trace contract validation only",
            "native_verified_by_parser": False,
            "phases": {name: metrics(*args) for name,args in phases.items()},
            "sampled_peak_pss_kib": max(s["pss_kib"] for s in samples),
            "max_sample_gap_ms": ms(max(b-a for a,b in zip(sample_times,sample_times[1:]))),
            "peak_swap_pss_kib": max(s["swap_pss_kib"] for s in samples),
            "discarded_feedback_count": discarded}


def test():
    unit = 1_000_000
    digest = sha256(b"synthetic catalogue with 50k rows").hexdigest()
    trace = {"meta": {"schema": SCHEMA, "kind": "synthetic", "variant": "wave78",
                      "binary_sha256": "0"*64, "rows_before": 50000, "rows_applied": 50000,
                      "before_payload_sha256": digest, "after_payload_sha256": digest,
                      "refresh_accepted_count": 1, "refresh_window": "source",
                      "clock": "CLOCK_MONOTONIC", "source_tree_only": True,
                      "controlled_repaint": True, "source_released": False,
                      "detached_rehost_count": 1, "view_preserved": True,
                      "pin_preserved": True, "sample_interval_ns": 5*unit},
             "marks": dict(zip(PHASES, (t*unit for t in (0,30,33,54,73,98,109,130)))),
             "pss_samples": [{"ns": t*unit, "complete": True, "scope": "native-process-tree",
                              "pss_kib": 275_000+(4000 if t == 70 else 0),
                              "swap_pss_kib": 0, "process_count": 1}
                             for t in range(0, 131, 5)]}
    per_window = {"source": (10,20,40,50,80,90,112,122), "detached": (40,50,62,76,91)}
    trace["feedback"] = [{"ns": t*unit, "source": PRESENT, "window": surface,
                          "commit": i, "commit_ns": (t-1)*unit}
                         for surface,times in per_window.items() for i,t in enumerate(times)]
    trace["feedback"].append({"ns": 35*unit, "source": "wp_presentation_feedback.discarded",
                              "window": "detached", "commit": 22, "commit_ns": 33*unit})
    result = analyze(trace)
    assert result["phases"]["detach"]["first_present_ms"] == 10
    assert result["phases"]["refresh"]["worst_present_gap_ms"] == {"source":30,"detached":15}
    assert result["phases"]["refresh"]["sampled_peak_pss_kib"] == 279_000
    assert result["phases"]["close"]["first_present_ms"] == 14
    assert result["discarded_feedback_count"]["detached"] == 1
    assert not result["native_verified_by_parser"]
    invalid = (
        lambda t: t["meta"].update(after_payload_sha256="0"*64),
        lambda t: t["meta"].update(refresh_accepted_count=2),
        lambda t: t["meta"].update(clock="CLOCK_REALTIME"),
        lambda t: t["meta"].update(controlled_repaint=False),
        lambda t: t["meta"].update(pin_preserved=False),
        lambda t: t["feedback"][0].update(source="wl_callback.done"),
        lambda t: [f.update(commit_ns=55*unit) for f in t["feedback"]
                   if f["window"] == "source" and 73*unit <= f["ns"] <= 98*unit],
        lambda t: t["feedback"].append(t["feedback"][0]),
        lambda t: t["pss_samples"][5].update(complete=False),
        lambda t: t.update(pss_samples=t["pss_samples"][::12]),
        lambda t: t.update(feedback=[f for f in t["feedback"] if f["window"] != "detached"]),
        lambda t: t.update(feedback=[f for f in t["feedback"] if f["ns"] != 91*unit and f["ns"] != 76*unit]),
    )
    for edit in invalid:
        bad=copy.deepcopy(trace)
        edit(bad)
        try:
            analyze(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted incomplete or invalid trace")
    return {"test": "synthetic receipt: 1 accepted; invalid receipts rejected",
            "negative_cases": len(invalid), "witness": result,
            "example_trace": trace}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--self-test", action="store_true")
    group.add_argument("--trace", type=Path)
    args=parser.parse_args()
    result=test() if args.self_test else analyze(json.loads(args.trace.read_text()))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

