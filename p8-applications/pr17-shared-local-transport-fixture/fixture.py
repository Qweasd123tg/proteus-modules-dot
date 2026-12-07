"""Test process only: strict, bounded standalone messages over stdio and local HTTP."""
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
import json
import re
import socket
import sys
from threading import Lock, Thread
from typing import Callable
from uuid import UUID, uuid4

LIMIT = 2048


@dataclass(frozen=True)
class Start:
    key: str
    batch: tuple[int, ...]


@dataclass(frozen=True)
class Result:
    id: UUID


@dataclass(frozen=True)
class Receipt:
    id: UUID
    count: int
    total: int
    low: int
    high: int


@dataclass(frozen=True)
class Grant:
    # Only the host constructs this object. Request/transport code cannot select its authority.
    start: Callable[[Start], Receipt] | None = None
    read: Callable[[Result], Receipt] | None = None


class Refusal(Exception):
    pass


def pairs(rows):
    obj = dict(rows)
    if len(obj) != len(rows):
        raise ValueError("duplicate key")
    return obj


def parse(raw: bytes) -> Start | Result:
    if len(raw) > LIMIT:
        raise ValueError("oversize")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    if not isinstance(obj, dict):
        raise ValueError("expected object")
    if obj.get("op") == "start" and obj.keys() == {"op", "delivery_key", "input"}:
        key, data = obj["delivery_key"], obj["input"]
        if not isinstance(key, str) or not re.fullmatch("[a-zA-Z0-9_-]{1,64}", key):
            raise ValueError("bad delivery key")
        if not isinstance(data, dict) or data.keys() != {"values"}:
            raise ValueError("bad input")
        values = data["values"]
        if not isinstance(values, list) or not 1 <= len(values) <= 64 or any(
            type(v) is not int or not -1_000_000 <= v <= 1_000_000 for v in values
        ):
            raise ValueError("bad batch")
        return Start(key, tuple(values))
    if obj.get("op") == "result" and obj.keys() == {"op", "id"}:
        value = obj["id"]
        if isinstance(value, str) and len(value) == 36:
            ident = UUID(value)
            if str(ident) == value:
                return Result(ident)
    raise ValueError("unsupported request")


def error(code):
    return {"ok": False, "error": code}


def dispatch(grant: Grant, body: bytes) -> dict:
    try:
        request = parse(body)
    except (UnicodeError, ValueError, RecursionError):
        return error("invalid")
    try:
        if isinstance(request, Start):
            if grant.start is None:
                return error("denied")
            receipt = grant.start(request)
        else:
            if grant.read is None:
                return error("denied")
            receipt = grant.read(request)
    except Refusal as e:
        return error(str(e))
    return {"ok": True, "id": str(receipt.id), "aggregate": {
        "count": receipt.count, "sum": receipt.total, "min": receipt.low, "max": receipt.high,
    }}


class MockRegistry:
    """One RAM-only test store shared by separately bound installations."""
    def __init__(self):
        self.lock = Lock()
        self.by_key = {}
        self.by_id = {}
        self.starts = self.reads = self.computes = 0

    def bind(self, installation: object, *, allow_start: bool, allow_read: bool) -> Grant:
        def start(request):
            with self.lock:
                self.starts += 1
                address = (installation, request.key)
                prior = self.by_key.get(address)
                if prior is not None:
                    batch, receipt = prior
                    if batch != request.batch:
                        raise Refusal("conflict")
                    return receipt
                batch = request.batch
                receipt = Receipt(uuid4(), len(batch), sum(batch), min(batch), max(batch))
                self.by_key[address] = batch, receipt
                self.by_id[installation, receipt.id] = receipt
                self.computes += 1
                return receipt

        def read(request):
            with self.lock:
                self.reads += 1
                receipt = self.by_id.get((installation, request.id))
                if receipt is None:
                    raise Refusal("not_found")
                return receipt

        return Grant(start if allow_start else None, read if allow_read else None)


def http_handler(grant: Grant):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 8

        def do_POST(self):
            if self.path != "/fixture":
                self.close_connection = True
                self.reply(404, error("not_found"))
                return
            sizes = self.headers.get_all("Content-Length", [])
            if self.headers.get_all("Transfer-Encoding") or len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,4}", sizes[0]):
                self.close_connection = True
                self.reply(400, error("invalid"))
                return
            size = int(sizes[0])
            if size > LIMIT:
                self.close_connection = True
                self.reply(400, error("invalid"))
                return
            raw = self.rfile.read(size)
            response = dispatch(grant, raw) if len(raw) == size else error("invalid")
            status = {"invalid": 400, "denied": 403, "not_found": 404, "conflict": 409}.get(response.get("error"), 200)
            self.reply(status, response)

        def reply(self, status, response):
            raw = json.dumps(response, separators=(",", ":")).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            if self.close_connection:
                self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_):
            pass

    return Handler


def stdio(grant: Grant):
    while raw := sys.stdin.buffer.readline(LIMIT + 2):
        framed = raw.endswith(b"\n") and len(raw) <= LIMIT + 1
        result = dispatch(grant, raw[:-1]) if framed else error("invalid")
        print(json.dumps(result, separators=(",", ":")), flush=True)
        if not framed:
            # Do not interpret the tail of an oversized/unframed message.
            break


def child(pipe_role: str, inherited: tuple[int, ...]):
    registry = MockRegistry()
    owner, other = object(), object()
    bindings = {
        "owner": registry.bind(owner, allow_start=True, allow_read=True),
        "reader": registry.bind(owner, allow_start=False, allow_read=True),
        "other": registry.bind(other, allow_start=False, allow_read=True),
        "denied": Grant(),
    }
    sockets = [socket.socket(fileno=fd) for fd in inherited]
    threads = []
    for sock, binding in zip(sockets, bindings.values(), strict=True):
        thread = Thread(target=http_handler(binding), args=(sock, "local-test-peer", None))
        thread.start()
        threads.append(thread)
    try:
        print("ready", file=sys.stderr, flush=True)
        stdio(bindings[pipe_role])
    finally:
        for sock in sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        for thread, sock in zip(threads, sockets, strict=True):
            thread.join()
            sock.close()
        print(json.dumps({"starts": registry.starts, "reads": registry.reads,
                          "computes": registry.computes, "entries": len(registry.by_id)}), file=sys.stderr, flush=True)


if __name__ == "__main__":
    # Test-only: four preopened socketpairs supplied by the harness. No listening socket.
    if len(sys.argv) != 7 or sys.argv[1] != "--fixture-child":
        raise SystemExit(2)
    child(sys.argv[2], tuple(map(int, sys.argv[3:])))
