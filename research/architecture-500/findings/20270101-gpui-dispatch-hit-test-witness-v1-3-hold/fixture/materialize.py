#!/usr/bin/env python3
"""Strict source-only assembly of a fresh isolated GPUI phase stage."""
import hashlib,json,re,sys,tomllib
from pathlib import Path

assert len(sys.argv)==4 and sys.argv[1]=="--explicit-source-stage-grant"
inputs=Path(sys.argv[2]).resolve()
dest=Path(sys.argv[3]).resolve()
assert not dest.exists()
BASE="d8be13bd603ce4307ec108d38172403882690790"
PRODUCT="f7bceb03db73c934f28c5e6eb8ac2b6a9bab1fd6f83ed504841bca0d95ff61a8"
PRIOR_FIXTURE="4192200678697a5463a3440fbb37b388efc950b82b2d1edf0106e7ba721d3a01"
FIXTURE="1f299ff5d17295e6c21ec3a2c10515afc09b88872ac133f2dacd35f1b3315ff7"
COMPILE_EVIDENCE="a98ae31387ca2acdfceec86d243021a4f760330e44219c4d6664973f285d2879"
PINS="0781ebce1a32246a4956d3b47072f20c581d17e16d95b07979cc248d68d38b77"
CARGO="ee7ef3697d64622cac187a12e4287bf55324114a6f8e5f58029c6358c95f23f5"
GUARD="817231dc68503ae037bbc6df71d45f999c2e4603f806c86aec6301c88416fbd8"
EVIDENCE="687595bf43cc1c873aace96a5e507440877b1ea9c820a2f2a34c62ffea16df9d"
RUNNER="6d2426306b9e1cdb9d7cae565b17fa57eaa001de4f8b4587abbdf8b6dadc7afd"
paths={
 "vendor/gpui-fast/src/window.rs":("window.rs","e0454a91297fe0a9dd7d204f6b701236e8843465","9f486cdc57c7a516f4a7258240c2aa3e0c87037c"),
 "vendor/gpui-fast/src/fast/composition.rs":("composition.rs","d020c420b8ab886570e3855ff7c94e0d0b3f14f9","573256ba77d8300cbbf6407e403bdcc54b37a05b"),
 "vendor/gpui-fast/src/fast/beyond_window/outside_press.rs":("outside_press.rs","bc06298e014275f791ef41e1f97e820b951ac111","c3cb9ba577d1d7093f0fca5095a43d466eb59668"),
}
sha=lambda b:hashlib.sha256(b).hexdigest()
def git_blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def identity(b):return {"bytes":len(b),"sha256":sha(b),"git_blob":git_blob(b)}
def read(name):
 p=inputs/name;assert p.is_file() and not p.is_symlink()
 return p.read_bytes()
def by_sha(name,expected):
 b=read(name);assert sha(b)==expected,(name,sha(b));return b
def by_blob(name,expected):
 b=read(name);assert git_blob(b)==expected,(name,git_blob(b));return b

patch=by_sha("candidate.patch",PRODUCT)
fixture_bytes=by_sha("main.rs",FIXTURE)
fixture=fixture_bytes.decode("utf-8")
manifest=by_sha("Cargo.toml",CARGO)
pins_bytes=by_sha("pins.json",PINS)
guard=by_sha("phase.py",GUARD)
runner=by_sha("run.py",RUNNER)
evidence=by_sha("resolver-evidence.json",EVIDENCE)
build_evidence=by_sha("compile-evidence.json",COMPILE_EVIDENCE)
proof=json.loads(build_evidence)
prior=dest.parent/proof["prior_stage"]
assert prior.is_dir() and not prior.is_symlink() and prior.resolve().parent==dest.parent
prior_source=prior/"src/main.rs"
assert not prior_source.is_symlink() and sha(prior_source.read_bytes())==PRIOR_FIXTURE
before=prior_source.read_text()
delta=proof["fixture_delta"]
assert before.count(delta["old"])==2 and before.replace(delta["old"],delta["new"])==fixture
assert fixture.replace(delta["new"],delta["old"])==before
lock=by_blob("Desktop.Cargo.lock","f9bb0e8eaa71a9b40f363e72ea5d7c982129a8d7")
geometry=by_blob("geometry.rs","26ff5952466fd68d541efdbe5ce3d10265e6c1c9")
pointer=by_blob("pointer.rs","e870a3271a8387cd2d8aa4ead4b5fa08eb272e53")
pins=json.loads(pins_bytes);assert pins["base"]==BASE and pins["root_lock"]==git_blob(lock)
authority={(q["name"],q["version"]):q.get("checksum") for q in tomllib.loads(lock.decode())["package"]}
assert len(pins["packages"])==30 and len({(q["name"],q["version"]) for q in pins["packages"]})==30
assert all(authority[(q["name"],q["version"])]==q["sha256"] for q in pins["packages"])
blocks=re.split(r"(?m)(?=^diff --git a/)",patch.decode())
assert blocks[0]=="" and len(blocks)==4
pre,post,hcount={},{},0
def apply(raw,hunks,rev=False):
 lines=raw.decode().splitlines(True)
 previous=-1
 changes=[]
 for old_start,old_n,new_start,new_n,old,new in hunks:
  at,n,src,dst=(new_start,new_n,new,old) if rev else (old_start,old_n,old,new)
  index=at-1 if n else at
  assert index>=previous and lines[index:index+n]==src
  changes.append((index,n,dst));previous=index+n
 for index,n,dst in reversed(changes):lines[index:index+n]=dst
 return "".join(lines).encode()
for block in blocks[1:]:
 m=re.match(r"diff --git a/(\S+) b/(\S+)\n",block)
 assert m and m[1]==m[2] and m[1] in paths and m[1] not in pre
 path=m[1];name,a,b=paths[path]
 raw=by_blob(name,a)
 h=re.split(r"(?m)^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@[^\n]*\n",block)
 assert (len(h)-1)%5==0
 hunks=[]
 for i in range(1,len(h),5):
  old_start,old_n,new_start,new_n=int(h[i]),int(h[i+1] or 1),int(h[i+2]),int(h[i+3] or 1)
  lines=h[i+4].splitlines(True)
  assert all(l[0] in " +-" for l in lines)
  old=[l[1:] for l in lines if l[0]!="+"];new=[l[1:] for l in lines if l[0]!="-"]
  assert len(old)==old_n and len(new)==new_n
  hunks.append((old_start,old_n,new_start,new_n,old,new))
 after=apply(raw,hunks)
 assert git_blob(after)==b and apply(after,hunks,True)==raw
 pre[path]=raw;post[path]=after;hcount+=len(hunks)
assert set(pre)==set(paths) and hcount==12
w=pre["vendor/gpui-fast/src/window.rs"].decode()
wa=post["vendor/gpui-fast/src/window.rs"].decode()
c=pre["vendor/gpui-fast/src/fast/composition.rs"].decode()
ca=post["vendor/gpui-fast/src/fast/composition.rs"].decode()
g=geometry.decode();p=pointer.decode()
def lines(s,a,b):return "".join(s.splitlines(True)[a-1:b])
def cut(s,a,b):
 i=s.index(a);j=s.index(b,i+len(a))
 return s[i:j].rstrip()+"\n"
def qualify(s,arm):
 return s.replace("crate::fast::","crate::"+arm+"::fast::").replace("crate::window::","crate::"+arm+"::window::")
pieces={
 "pixels":lines(g,2767,2768),
 "pixels_display":cut(g,"impl Display for Pixels {","impl std::iter::Sum for Pixels {"),
 "pixels_order":cut(g,"impl Eq for Pixels {}","impl std::hash::Hash for Pixels {"),
 "point":lines(g,85,91),
 "point_clone":cut(g,"impl<T: Clone + Debug + Default + PartialEq> Clone for Point<T> {","impl<T: Clone + Debug + Default + PartialEq + Display> Display for Point<T> {"),
 "size":lines(g,396,402),
 "size_debug":cut(g,"impl<T> Eq for Size<T>","impl<T: Clone + Debug + Default + PartialEq + Display> Display for Size<T> {"),
 "bounds":lines(g,723,730),
 "bounds_contains":lines(g,1500,1505),
 "hit_test":lines(w,774,778),
 "hitbox_id":lines(w,794,795),
 "hitbox_contents":cut(w,"/// Tests the clipped vertical axis first,","/// A rectangular region that potentially blocks hitboxes inserted prior."),
 "hitbox":lines(w,926,937),
 "hitbox_behavior":cut(w,"#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]\npub enum HitboxBehavior","/// An identifier for a tooltip."),
 "content_mask":lines(w,2983,2989),
 "composition_key":cut(c,"slotmap::new_key_type! {","/// The renderer or platform facility"),
 "composition_old":cut(c,"#[derive(Default)]\npub(crate) struct SurfaceInput {","fn begin_input("),
 "composition_new":cut(ca,"#[derive(Default)]\npub(crate) struct SurfaceInput {","fn begin_input("),
 "pointer_hit":cut(p,"pub(crate) fn hit_test(window: &Window, frame: &Frame) -> HitTest {","/// Records the hover state"),
}
assert all(v in fixture for v in pieces.values())
frame=cut(w,"    pub(crate) fn hit_test(&self, position: Point<Pixels>) -> HitTest {","    pub(crate) fn focus_path(&self)")
for arm,comp in (("before",c),("after",ca)):
 assert qualify(frame,arm) in fixture
 comp_hit=cut(comp,"pub(crate) fn hit_test(\n    frame: &crate::window::Frame,","impl SurfaceStarts {")
 assert qualify(comp_hit,arm) in fixture
 pieces["composition_hit_"+arm]=comp_hit
old_dispatch=cut(w,"    fn dispatch_mouse_event(&mut self, event: &dyn Any, cx: &mut App) {","\n        #[cfg(any(feature = \"inspector\", debug_assertions))]")
assignment=next(l for l in old_dispatch.splitlines() if "self.mouse_hit_test =" in l)
assert qualify(assignment,"before") in fixture
new_dispatch=cut(wa,"    pub(crate) fn invalidate_dispatch_hit_test(&mut self) {","    fn dispatch_mouse_event(&mut self, event: &dyn Any, cx: &mut App) {")
assert qualify(new_dispatch,"after") in fixture
pieces.update(frame_hit_test=frame,old_dispatch=old_dispatch,new_dispatch=new_dispatch)
stage={"src/main.rs":fixture_bytes,"Cargo.toml":manifest,"pins.json":pins_bytes,"phase.py":guard,"run.py":runner,"resolver-evidence.json":evidence,"compile-evidence.json":build_evidence,
       "sources/candidate.patch":patch,"sources/Desktop.Cargo.lock":lock,"sources/geometry.rs":geometry,"sources/pointer.rs":pointer}
for path,(name,_,_) in paths.items():
 stage["sources/before/"+name]=pre[path];stage["sources/after/"+name]=post[path]
# Only after all identities, literal context, reverse and source slices pass.
dest.mkdir()
for name,b in stage.items():
 out=dest/name;out.parent.mkdir(parents=True,exist_ok=True)
 with out.open("xb") as f:f.write(b)
result={"status":"source-only","base":BASE,"product_sha256":PRODUCT,"fixture_sha256":FIXTURE,
        "strict_hunks":hcount,"files":{n:identity(b) for n,b in stage.items()},
        "extracts":{n:sha(s.encode()) for n,s in pieces.items()},
        "actual_fixture_lock":"not generated; genuine locked archives/offline resolution only after separate grant"}
with (dest/"materialization.json").open("x") as f:json.dump(result,f,indent=2);f.write("\n")
print(json.dumps({"status":"source-only","strict_hunks":hcount,"fixture_sha256":FIXTURE,
                  "receipt_sha256":sha((dest/"materialization.json").read_bytes())}))
