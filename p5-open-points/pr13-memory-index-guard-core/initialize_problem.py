"""Synthetic benign v3 initialization refusal; not the SQLite worker."""
import json, sys
request = json.loads(sys.stdin.readline())
assert request["jsonrpc"] == "2.0" and request["method"] == "initialize"
assert request["id"].endswith(":0")
print(json.dumps({"jsonrpc":"2.0","id":request["id"],"error":{
    "code":-32001,"message":"SQLite memory index incomplete; check an offline copy."}}),flush=True)
