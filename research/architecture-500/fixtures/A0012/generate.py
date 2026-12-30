from pathlib import Path
import difflib
D=Path(__file__).parent
s=(D/'gpui-lab/src/session.rs').read_text()
u=(D/'gpui-lab/src/ui/transcript.rs').read_text()
w=(D/'branding/wire.rs').read_text()
prev=Path('w423-android-stable/fixture.rs').read_text()
mock=prev[:prev.index('    pub fn continues_tool_run')]
cont=w[w.index('    pub fn continues_tool_run('):w.index('\n#[derive(Clone, PartialEq, Serialize, Deserialize)]\npub struct TurnInfo')]
th=prev[prev.index('struct Thread{'):prev.index('    pub(crate) fn activity_may_precede')]
activity=s[s.index('    pub(crate) fn activity_may_precede'):s.index('    pub fn idle(')]
proj=s[s.index('    pub fn display_rows(&self)'):s.index('\nfn scan_live_markers')]
runs=s[s.index('#[derive(PartialEq, Eq)]\nenum RunKey'):s.index('pub fn prompt_id(')]
row=s[s.index('#[derive(Clone, Debug)]\npub enum Row'):s.index('\n#[cfg(test)]\n#[test]\nfn return_to_a_large_form')]
status=s[s.index('#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]\npub enum ToolStatus'):s.index('impl ToolStatus')]
group=s[s.index('#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]\npub(crate) struct ToolGroup'):s.index('impl ToolGroup')]
old=u[u.index('fn replace_virtual_rows('):u.index('\n#[cfg(test)]\n#[test]\nfn new_activity')]
guard='''    // A complete stable snapshot with no Activity cannot move a raw
    // boundary. Keep the existing projection, including each group memo.
    // The caller still runs its normal row measurement and anchor handling.
    if stable == thread.rows.len() && !had_activity && !activity
        && matches!(items.first(), Some(Row::Earlier)) == earlier
        && items.last().is_some_and(|row| match row {
            Row::Message(index) => *index + 1 == stable,
            Row::Tools(range, _) => range.end == stable,
            Row::Earlier | Row::Activity => false,
        })
    {
        compact_projection(items);
        return items.len();
    }
'''
needle='    let earlier = thread.has_earlier_row();\n'
assert u.count(needle)==1
patched=u.replace(needle,needle+guard)
new=old[:old.index('\nfn compact_projection')].replace(needle,needle+guard).replace('fn replace_virtual_rows','fn candidate')
(D/'projection.patch').write_text(''.join(difflib.unified_diff(u.splitlines(keepends=True),patched.splitlines(keepends=True),fromfile='a/gpui-lab/src/ui/transcript.rs',tofile='b/gpui-lab/src/ui/transcript.rs')))
helpers=prev[prev.index('fn next('):prev.index('fn stable_from(')]+prev[prev.index('fn set_memos('):prev.index('fn parity()')]
test=r'''
fn check(old_thread:&Thread,new_thread:&Thread,stable:usize,compact:bool) {
    let mut a=project(old_thread,compact);set_memos(&mut a);let mut b=a.clone();
    let a_prefix=replace_virtual_rows(new_thread,&mut a,stable,old_thread.thinking,compact);
    let b_prefix=candidate(new_thread,&mut b,stable,old_thread.thinking,compact);
    assert_eq!(a_prefix,b_prefix);
    assert_eq!(a,b);
    for(a,b) in a.iter().zip(&b){if let(Row::Tools(_,a),Row::Tools(_,b))=(a,b){assert_eq!(a.get(),b.get());}}
}
fn main(){
 let mut seed=42u64; let mut count=0;
 for k in 0..20000{
    let n=(next(&mut seed)%250+1)as usize;let mode=(next(&mut seed)%25)as usize;
    let compact=next(&mut seed)%2==0;let activity=next(&mut seed)%2==0;let earlier=next(&mut seed)%2==0;
    let start=(next(&mut seed)%n as u64)as usize;let a=thread(0,n,start,mode,activity,earlier);
    for case in 0..6{
      let mut b=thread(0,n,start,mode,activity,earlier);let mut stable=n;
      match case{
       0=>{},
       1=>{b.thinking=!activity;},
       2=>{b.earlier=!earlier;},
       3=>{b.rows.pop_back();stable-=1;},
       4=>{b.rows.push_back(row(n,mode));},
       5=>{stable=(next(&mut seed)%n as u64)as usize;for i in stable..n{b.rows[i]=row(i,mode+1);}},
       _=>unreachable!()
      }
      b.start=b.start.min(b.rows.len());b.first_archived_queue=b.rows.iter().take(b.start).position(|r|r.id.starts_with("queued-"));
      check(&a,&b,stable,compact);count+=1;
    }
 }
 for n in [5000,50000]{for mode in [0,3,4,7]{for compact in [false,true]{for earlier in [false,true]{let a=thread(0,n,n-100,mode,false,earlier); check(&a,&a,n,compact);count+=1;}}}}
 println!("{count} exact mixed projection comparisons including 5k/50k, prefix and memo parity");
}
'''
(D/'model.rs').write_text(mock+cont+th+activity+proj+runs+status+group+row+old+new+helpers+test)
