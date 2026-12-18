"""Offline structural patch sizing from real Markdown views; never sent on wire."""
import importlib.util,json,sys,hashlib
from pathlib import Path
s=importlib.util.spec_from_file_location("wire",Path(__file__).with_name("measure-worker.py"))
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
binary=sys.argv[1]

class Capture(m.Render):
    def read(self):
        frame,size=super().read()
        if frame.get("type")=="view":
            self.latest=frame
        return frame,size

def case(base,suffix):
    w=Capture(binary,"ack")
    try:
        old,_=w.render(base,1)
        new,counts=w.render(base+suffix,2)
        complete=w.latest.copy()
        # Same short fixed request ID for all serialized proxy envelopes.
        complete["content_render"]={"request_id":"R"}
        a,b=old["children"],new["children"]
        common=0
        while common < min(len(a),len(b)) and a[common]==b[common]:
            common+=1
        meta={k:v for k,v in new.items() if k!="children"}
        assert meta=={k:v for k,v in old.items() if k!="children"}
        def envelope(root):
            clone=complete.copy()
            clone["root"]=root
            return len(m.encode(clone))
        def rebuild(rows):
            data=old.copy()
            data["children"]=rows
            assert m.encode(data)==m.encode(new)
        rebuild(a[:common]+b[common:])
        prefix=envelope({"keep_prefix":common,"suffix":b[common:]})
        edited=None
        speculative=None
        if len(a)==len(b):
            changes=[(i,y) for i,(x,y) in enumerate(zip(a,b)) if x!=y]
            c=a.copy()
            for index,value in changes:
                c[index]=value
            rebuild(c)
            edited=[i for i,_ in changes]
            speculative=envelope({"replace_at":changes})
        # Closing and independently re-rendering is a parser correctness check,
        # not a required property of the hypothetical output encoding.
        w.close()
        fresh,_=w.render(base+suffix,1,session="/fresh",scope="fresh")
        assert m.encode(fresh)==m.encode(new)
        return {"base_utf8_bytes":len(base.encode()),"append_utf8_bytes":len(suffix.encode()),
                "actual_ndjson":{"in":counts[0],"full_view":counts[1],"done":counts[2]},
                "before_children":len(a),"after_children":len(b),"keep_prefix_children":common,
                "changed_indexes":edited,"normalized_hypothetical":{"full_view":len(m.encode(complete)),
                 "prefix_replacement":prefix,"disjoint_index_replacement":speculative},
                 "exact_reconstruction":True,"root_sha256":hashlib.sha256(m.encode(new)).hexdigest()}
    finally: w.stop()

mix=m.document("mixed",12000)
first_ref="[Read documentation][manual]\n\n"+mix+"\n"
result={
  "archived_late_forward_reference":case(first_ref,"\n[manual]: https://example.com/manual\n"),
  "early_reference_and_visible_tail":case(first_ref,"\n[manual]: https://example.com/manual\n\nVisible tail after definition.\n"),
  "unchanged_reference_and_visible_tail":case(mix,"abcde"*32),
  "shape_change_adds_child":case(mix,"\n\n```mermaid\nX-->Y\n```\n"),
}
w=result["early_reference_and_visible_tail"]
assert w["keep_prefix_children"]==0 and w["changed_indexes"] is not None
assert w["changed_indexes"][0]==0 and w["changed_indexes"][-1]==w["after_children"]-1,w
assert len(w["changed_indexes"])>=2,w
assert result["shape_change_adds_child"]["changed_indexes"] is None
print(json.dumps(result,ensure_ascii=False,indent=2))
