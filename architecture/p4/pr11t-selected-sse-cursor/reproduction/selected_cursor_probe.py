"""Verify the selected SSE cursor as a consumer, not by parsing its opaque revision."""
from loopback_probe import must
from paged_history_probe import LIMIT, check_page


def validate_tail(snapshot, rows, revision):
    start=max(0,len(rows)-LIMIT)
    cursor=snapshot.get("history")
    must(snapshot.get("transcript")==rows[start:] and isinstance(cursor,dict)
         and set(cursor)=={"before","revision","base"} and cursor["base"] is None
         and type(cursor["before"]) is int and cursor["before"]==start
         and isinstance(revision,str) and 0<len(revision)<=1024 and cursor["revision"]==revision,
         "selected wire tail/cursor did not name this confirmed display")
    return cursor


def follow_pages(snapshot, rows, page_client, revision):
    cursor=validate_tail(snapshot,rows,revision)
    end=cursor["before"]
    parts=[snapshot["transcript"]]
    positions=[]
    while True:
        # Query precisely the cursor from the snapshot, including the real
        # empty page at before=0. Never derive a revision from event seq.
        positions.append(end)
        page=check_page(page_client.get(("revision",cursor["revision"]),("before",end)),
                        rows,end,revision)
        parts.append(page["messages"])
        if page["start"]==0:
            break
        must(page["start"]<end,"history continuation did not make progress")
        end=page["start"]
    restored=[row for part in reversed(parts) for row in part]
    must(restored==rows and len({x["message_id"] for x in restored})==len(rows),
         "selected snapshot and named pages skipped, duplicated or reordered text rows")
    return positions
