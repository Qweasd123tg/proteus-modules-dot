#!/usr/bin/env python3
"""Make three harmless, deterministic PR10f test projection rows."""
import json
from pathlib import Path
import sys

session = "ea52751a-1bcc-4ca5-abce-dccbc059caff"
record_ids = [
    "0d6098f4-be87-4a30-8217-23ac59a9feb4",
    "f7711647-bbcb-4fe8-8708-2ae666958992",
    "cf03b2e9-8c23-4b41-86d8-16a3e6e6b734",
]
manifest = dict(complete_session=False, row_count=len(record_ids), session_id=session,
                source_last_seq=len(record_ids))
export = dict(ordered_projection_version=1, manifest=manifest,
              rows=[dict(session_seq=i, session_id=session, record_id=key, payload={})
                    for i,key in enumerate(record_ids,1)])
with Path(sys.argv[1]).open("x",encoding="utf-8") as f:
    json.dump(export,f,separators=(",",":"))
    f.write("\n")
