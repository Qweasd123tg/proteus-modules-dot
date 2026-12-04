#!/usr/bin/env python3
"""Reduce GPUI Wayland pacing capture, without inferring displayed frames."""
import argparse
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path

COLUMNS = ['monotonic_ns', 'event', 'window', 'surface', 'callback', 'pending', 'detail']
HEADER = re.compile(r'# gpui_wayland_pacing_v1 clock=CLOCK_MONOTONIC dropped=(\d+) clock_misses=(\d+)\n?')
RENDER = {'RendererSucceeded', 'RendererRejected'}
WIRE_DONE = {'CallbackDoneAccepted', 'CallbackDoneIgnored'}
U32_MASK = (1 << 32) - 1
VERIFIED_CLOCK = 'niri-v25.11-same-monotonic'
CADENCES = ['CallbackDoneAccepted', 'LocalPingAccepted', 'InputRetryAccepted', 'FrameRetryAccepted', 'RendererSucceeded']


def distribution(samples, refresh_hz):
    if not samples:
        return {'samples': 0}
    s = sorted(samples)
    budget = 1e9 / refresh_hz
    return {'samples': len(s), 'p50_ms': s[math.ceil(len(s)*.5)-1]/1e6,
            'p95_ms': s[math.ceil(len(s)*.95)-1]/1e6, 'max_ms': s[-1]/1e6,
            'over_one_refresh_budget': sum(x > budget for x in s),
            'over_two_refresh_budgets': sum(x > 2 * budget for x in s)}


def niri_callback_timing(rows, refresh_hz):
    # Niri v25.11 + its locked Smithay: integer milliseconds, wrapping u32.
    if any(not 0 <= stamp <= U32_MASK for _, stamp in rows):
        raise ValueError('callback detail is not an unsigned 32-bit clock value')
    age_ms = [(local // 1_000_000 - stamp) & U32_MASK for local, stamp in rows]
    sent = [local // 1_000_000 - age for (local, _), age in zip(rows, age_ms)]
    wire_gaps = [b-a for a,b in zip(sent,sent[1:])]
    if any(age > 60_000 for age in age_ms) or any(gap < 0 for gap in wire_gaps):
        raise ValueError('callback timestamps inconsistent with the asserted peer/clock or too old')
    return {
        'assumed_verified_clock': VERIFIED_CLOCK,
        'callbacks_of_selected_class': len(rows),
        'compositor_sample_gaps_quantized': distribution([x*1_000_000 for x in wire_gaps], refresh_hz),
        'app_disposition_gaps': distribution([r[0]-l[0] for l,r in zip(rows,rows[1:])], refresh_hz),
        'sample_to_app_age_quantized_not_presentation': distribution([x*1_000_000 for x in age_ms], refresh_hz),
    }


DESKTOP_3F9 = 'desktop-3f9c974'
DESKTOP_141 = 'desktop-1415796'
RENDERER_CONTRACTS = (DESKTOP_3F9, DESKTOP_141)
MARKERS = {'ScrollSurfaceSubmitted', 'ScrollSurfaceFullFrame'}


def reduce(path, begin, end, scope, refresh_hz, callback_clock=None, renderer_contract=None):
    if renderer_contract is not None and renderer_contract not in RENDERER_CONTRACTS:
        raise ValueError('unsupported renderer event contract')
    # Source contract: one synchronous draw emits at most one route marker;
    # the selected window's next row must be its terminal render result.
    marker = None
    route_counts = Counter()
    route_durations = {k: [] for k in ['child', 'full', 'rejected']}

    if begin < 0 or begin >= end or not math.isfinite(refresh_hz) or refresh_hz <= 0:
        raise ValueError('expected nonempty monotonic interval and positive finite refresh')
    if not all(x > 0 for x in scope):
        raise ValueError('expected nonzero window and surface IDs')
    if callback_clock not in (None, VERIFIED_CLOCK):
        raise ValueError('unknown or unverified callback clock')
    counts = Counter()
    cadence = {ev: [] for ev in CADENCES}
    durations = {ev: [] for ev in sorted(RENDER)}
    wire = []
    scopes = Counter()
    first = prev = None
    with path.open('rb') as raw:
        if raw.seek(0, 2) == 0:
            raise ValueError('empty capture')
        raw.seek(-1, 2)
        if raw.read(1) != b'\n':
            raise ValueError('capture ends in an incomplete physical line')
    with path.open(newline='') as f:
        match = HEADER.fullmatch(f.readline())
        if not match:
            raise ValueError('unrecognized capture header/clock')
        if any(map(int, match.groups())):
            raise ValueError('capture dropped rows or missed clock reads; repeat with shorter capture')
        rows = csv.reader(f, strict=True)
        if next(rows, None) != COLUMNS:
            raise ValueError('unrecognized capture columns')
        for row in rows:
            if len(row) != len(COLUMNS):
                raise ValueError(f'incomplete row {rows.line_num}')
            ts, win, surf, cb, pending, detail = map(int, (row[0], *row[2:]))
            if min(ts,win,surf,cb,pending,detail)<0 or (prev is not None and ts<prev):
                raise ValueError(f'invalid monotonic capture row {rows.line_num}')
            if first is None:
                first = ts
            prev = ts
            ev = row[1]
            if renderer_contract and (win,surf) == scope:
                if marker and (ev not in RENDER or pending != marker[1]):
                    raise ValueError('ambiguous/missing renderer result after route marker')
                if ev in MARKERS:
                    marker = (ev, pending, ts)
                elif ev in RENDER:
                    if marker and marker[0] == 'ScrollSurfaceSubmitted' and ev != 'RendererSucceeded':
                        raise ValueError('child submission without matching renderer success')
                    marked = marker
                    marker = None
                    if begin <= ts < end:
                        # Elapsed is Instant::elapsed(), sampled immediately before
                        # the terminal row; ts-detail is an approximation, not a
                        # cross-clock join. Pre-window markers are exact evidence.
                        if detail > ts-begin or (marked and marked[2] < begin):
                            route_counts['left_boundary_ambiguous'] += 1
                        else:
                            route = ('rejected' if ev == 'RendererRejected' else
                                     'child' if marked and marked[0] == 'ScrollSurfaceSubmitted' else 'full')
                            route_counts[route] += 1
                            route_durations[route].append(detail)
            if not begin <= ts < end:
                continue
            scopes[win, surf] += 1
            if (win,surf) != scope:
                continue
            ev = row[1]
            counts[ev] += 1
            if callback_clock and ev in WIRE_DONE:
                wire.append((ts, detail))
            if ev in cadence:
                cadence[ev].append(ts)
            if ev in durations and detail <= ts - begin:
                durations[ev].append(detail)
    if marker:
        raise ValueError('capture ended with an incomplete render pair')
    if first is None or first > begin or prev < end:
        raise ValueError('capture does not bracket the requested active interval')
    if not counts:
        raise ValueError(f'no events in requested scope; active scopes: {list(scopes)}')
    qualified = route_counts['child'] + route_counts['full']
    return {
        'renderer_route_not_presentation': None if not renderer_contract else {
            'producer_contract_asserted': renderer_contract,
            'within_gesture_terminal_results': dict(sorted(route_counts.items())),
            'child_over_qualified_successful_submissions': [route_counts['child'], qualified],
            'local_duration_not_gpu_or_eligibility_time': {
                k: distribution(v,refresh_hz) for k,v in route_durations.items()
            },
        },
        'scope': {'window': scope[0], 'surface': scope[1]},
        'active_begin_ns': begin, 'active_end_ns_exclusive': end,
        'display_refresh_hz_for_budget_only': refresh_hz,
        'counts': dict(sorted(counts.items())),
        'gaps_within_event_series_not_present_intervals': {
            ev: distribution([b-a for a,b in zip(ts,ts[1:])], refresh_hz)
            for ev,ts in cadence.items()
        },
        'client_renderer_duration_either_route_not_gpu_time': {
            ev: distribution(series,refresh_hz) for ev,series in durations.items()
        },
        'unassigned_or_other_scope_event_counts': {
            f'{w}/{s}': n for (w,s),n in sorted(scopes.items()) if (w,s)!=scope
        },
        'wire_callback_clock_for_accepted_and_ignored': niri_callback_timing(wire, refresh_hz) if callback_clock else None,
        'presentation_fps': None,
    }


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture', type=Path)
    for arg in ('begin-ns', 'end-ns', 'window', 'surface'):
        p.add_argument('--'+arg, type=int, required=True)
    p.add_argument('--refresh-hz', type=float, required=True)
    p.add_argument('--callback-clock', choices=(VERIFIED_CLOCK,),
                   help='opt in only after verifying direct niri peer build + shared CLOCK_MONOTONIC namespace')
    p.add_argument('--renderer-contract', choices=RENDERER_CONTRACTS,
                   help='verified producer only; one continuous window/surface lifetime')
    a = p.parse_args()
    try:
        print(json.dumps(reduce(a.capture,a.begin_ns,a.end_ns,(a.window,a.surface),a.refresh_hz,a.callback_clock,a.renderer_contract),
                         ensure_ascii=False, indent=2))
    except (ValueError, OSError, csv.Error) as exc:
        p.error(str(exc))
