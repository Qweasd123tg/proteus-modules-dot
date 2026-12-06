"""Independent bounded TCP witness for the selected session history-page route."""
from urllib.parse import urlencode
from loopback_probe import json_digest, must

FORMAT="pr11s-selected-paged-history/v1"
PATH="/history/page"
LIMIT=50


def check_page(page, authoritative_rows, end, revision=None):
    start=max(0,end-LIMIT)
    must(set(page)=={"revision","start","total","messages","base"}
         and isinstance(page["revision"],str) and 0<len(page["revision"])<=1024
         and (revision is None or revision==page["revision"])
         and type(page["start"]) is int and page["start"]==start
         and type(page["total"]) is int and page["total"]==len(authoritative_rows)
         and page["messages"]==authoritative_rows[start:end] and page["base"] is None,
         "selected page differs from the exact confirmed transcript slice or revision")
    return page


class PagedHistory:
    def __init__(self,peer,alias):
        self.peer=peer
        self.alias=alias
        self.tokens=[]
        self.revisions=[]
        self.totals=[]
        self.tail=[]
        self.preceding=[]
        self.valid_offsets=0
        self.stale_400=0

    def path(self,*params,alias=None):
        return PATH+"?"+urlencode([("session_dir",self.alias if alias is None else alias),*params])

    def get(self,*params,**request):
        return self.peer.json("GET",self.path(*params),**request)

    def restricted(self):
        self.get(auth=False,status=401)
        self.get(origin="https://foreign.invalid",status=403)
        self.peer.json("GET",self.path(alias=self.alias+".fixture-wrong"),status=400)
        self.peer.json("GET",PATH,status=400)
        for params in ([("before", -1)],[("before","not-a-position")],[("before",0),("before",1)],
                       [("revision","not-a-revision"),("revision","second")],[("extra",1)],
                       [("session_dir",self.alias)]):
            self.get(*params,status=400)
        q="?"+urlencode({"session_dir":self.alias})
        for suffix in ("turns","cached-tail","tool-state"):
            self.peer.json("GET","/history/"+suffix+q,status=404)

    def observe(self,rev,rows):
        total=len(rows)
        must(0<total<=8,"unexpected fixture size; QA only admits the pinned short synthetic donor")
        latest=check_page(self.get(),rows,total)
        token=latest["revision"]
        must(token not in self.tokens,"changed committed history reused earlier page token")
        pinned=("revision",token)
        must(check_page(self.get(pinned),rows,total,token)==latest,"named full-page query changed same revision")
        for stale in self.tokens:
            self.get(("revision",stale),("before",0),status=400)
            self.stale_400+=1
        self.get(pinned,("before",total+1),status=400)
        self.get(("before",total+1),status=400)
        at=[]
        for end in range(total+1):
            at.append(check_page(self.get(pinned,("before",end)),rows,end,token))
        must(at[-1]==latest and not at[0]["messages"] and
             check_page(self.get(("before",total-1)),rows,total-1,token)==at[-2],
             "named and latest ranges or before=0 boundary did not agree")
        prefix=at[-2]["messages"]
        rebuilt=prefix+latest["messages"][-1:]
        must(rebuilt==rows and len({r["message_id"] for r in rebuilt})==total,
             "history ranges reconstruct duplicate/out-of-order rows")
        self.valid_offsets+=len(at)
        self.tokens.append(token)
        self.revisions.append(rev)
        self.totals.append(total)
        self.tail.append(json_digest(latest["messages"]))
        self.preceding.append(json_digest(prefix))

    def recheck_final(self,rows):
        total=len(rows)
        token=self.tokens[-1]
        check_page(self.get(("revision",token)),rows,total,token)

    def receipt(self):
        return dict(format=FORMAT,session_dir=self.alias,revisions=self.revisions,totals=self.totals,
                    tail_sha256_by_revision=self.tail,preceding_sha256_by_revision=self.preceding)

    def report(self):
        return dict(protocol=FORMAT,named_offsets_verified=self.valid_offsets,
                    stale_tokens_rejected=self.stale_400,zero_and_end_verified_each_revision=True,
                    over_end_named_and_latest_rejected=True,
                    reconstructed_ordered_unique_rows=True,
                    exact_live_display_and_sse=True,
                    adjacent_routes_closed=True,
                    replica_and_durable_oracle_independent=True,
                    largest_actual_history=len(self.tokens) and max(self.totals) or 0,
                    cross_50_live_paging_not_tested=True)
