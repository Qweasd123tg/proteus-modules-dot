#![allow(dead_code, private_interfaces)]
use std::{cell::OnceCell,collections::VecDeque,ops::Range};
mod uuid {#[derive(Clone,Copy,PartialEq,Eq)]pub struct Uuid(u128);impl Uuid{pub fn is_nil(self)->bool{self.0==0}}}
#[derive(Clone)]enum Role{User,Assistant,Reasoning,Tool,System}
#[derive(Clone)]struct Layout{chain:Option<String>}
#[derive(Clone)]struct Child{watch:uuid::Uuid}
#[derive(Clone)]struct Message{id:String,role:Role,tool_span:Option<Range<usize>>,prefix:Option<()>,turn:Option<()>,tool_layout:Option<Layout>,tool_name:Option<String>,child:Option<Child>}
impl Message{
    pub fn continues_tool_run(&self, next: &Self) -> bool {
        let member =
            |row: &Self| matches!(row.role, Role::Tool | Role::Reasoning) && row.prefix.is_none();
        matches!((&self.tool_span, &next.tool_span), (Some(a), Some(b))
            if a.end == b.start && !a.is_empty() && !b.is_empty())
            && self.turn.is_none()
            && member(self)
            && member(next)
    }
}
struct Thread{rows:VecDeque<Message>,start:usize,first_archived_queue:Option<usize>,earlier:bool,thinking:bool,clipped:bool}
impl Thread{
 fn previous(&self)->Option<()>{self.earlier.then_some(())}
 fn thinking(&self)->bool{self.thinking}
    pub(crate) fn activity_may_precede(&self, stable: usize) -> bool {
        self.activity_not_before() < stable
    }

    pub(crate) fn activity_not_before(&self) -> usize {
        self.first_archived_queue.unwrap_or(self.start)
    }

    pub fn display_rows(&self) -> Vec<Row> {
        let mut out = vec![];
        self.for_each_display_row(|row| out.push(row));
        out
    }

    pub fn has_earlier_row(&self) -> bool {
        self.previous().is_some() || self.clipped
    }

    pub fn for_each_display_row(&self, emit: impl FnMut(Row)) {
        self.for_each_display_row_from(0, self.thinking(), true, None, emit);
    }

    pub fn for_each_display_row_from(
        &self, mut at: usize, activity: bool, compact_tools: bool, mut preserved_tool_end: Option<usize>,
        mut emit: impl FnMut(Row),
    ) {
        let end = self.rows.len();
        if end.saturating_sub(at) >= 4_096
            && self.rows.get(at).is_some_and(|row| !matches!(row.role, Role::Tool | Role::Reasoning))
        {
            // The normal projector cannot emit Activity before this proof.
            // Stop at that position, or earlier when a tool needs grouping.
            let plain_end = if activity {
                self.first_archived_queue.unwrap_or(self.start).max(at).min(end)
            } else {
                end
            };
            if plain_end - at >= 4_096 {
                if at == 0 && self.has_earlier_row() {
                    emit(Row::Earlier);
                }
                at = self.emit_plain_prefix(at, plain_end, &mut emit);
                // The first row is already known non-tool and consumed the
                // old first-row hint just as in the unbatched projector.
                preserved_tool_end = None;
            }
        }
        self.for_each_display_row_until(at, end, activity, compact_tools, preserved_tool_end, emit);
    }

    #[inline(never)]
    fn emit_plain_prefix(&self, mut at: usize, end: usize, emit: &mut impl FnMut(Row)) -> usize {
        for next in self.rows.range(at..end) {
            if matches!(next.role, Role::Tool | Role::Reasoning) {
                break;
            }
            emit(Row::Message(at));
            at += 1;
        }
        at
    }

    /// A successful prepend inserted exactly `added` raw rows. Reuse the
    /// already projected suffix if no tool chain or activity moves at the seam.
    pub(crate) fn prepend_projected_rows(
        &self, items: &mut Vec<Row>, added: usize, compact_tools: bool,
    ) -> bool {
        if added == 0 || added >= self.rows.len() {
            return false;
        }
        // A prepend leaves the live run unchanged. But a queued row in the
        // new prefix can move the existing activity row ahead of the seam.
        let thinking = self.thinking();
        if thinking && self.first_archived_queue.is_some_and(|row| row < added) {
            return false;
        }
        let previous_earlier = usize::from(matches!(items.first(), Some(Row::Earlier)));
        let leading_activity = usize::from(matches!(items.get(previous_earlier), Some(Row::Activity)));
        if (leading_activity != 0 && !thinking)
            || items.get(previous_earlier + leading_activity).and_then(Row::first_raw) != Some(0)
        {
            return false;
        }
        let mut prefix = Vec::new();
        self.for_each_display_row_until(0, added, false, compact_tools, None, |row| prefix.push(row));
        if compact_tools
            && let Some(Row::Tools(range, _)) = prefix.last()
            && self.rows[added - 1].turn.is_none()
            && (self.rows[added - 1].continues_tool_run(&self.rows[added])
                || (self.rows[added - 1].tool_span.is_none() && self.rows[added].tool_span.is_none()
                    && run_key(&self.rows[range.start]) == run_key(&self.rows[added])))
        {
            return false;
        }
        for item in &mut items[previous_earlier..] {
            match item {
                Row::Message(raw) => *raw += added,
                Row::Tools(range, _) => {
                    range.start += added;
                    range.end += added;
                }
                // Earlier is replaced below. Activity stays at the same
                // point within the old suffix and has no raw index to shift.
                Row::Earlier | Row::Activity => {}
            }
        }
        items.splice(..previous_earlier, prefix);
        true
    }

    fn for_each_display_row_until(
        &self, mut at: usize, end: usize, mut activity: bool, compact_tools: bool,
        mut preserved_tool_end: Option<usize>,
        mut emit: impl FnMut(Row),
    ) {
        if at == 0 && self.has_earlier_row() {
            emit(Row::Earlier);
        }
        // The archive already records its first queued row on admission.
        // Until then we need not inspect text keys merely to place Activity.
        let mut queue_from = if activity {
            self.first_archived_queue.unwrap_or(self.start).max(at)
        } else {
            end
        };
        while at < end {
            let start = at;
            let tool_end = preserved_tool_end.take();
            let row = &self.rows[at];
            at += 1;
            if start >= queue_from && row.id.starts_with("queued-") {
                emit(Row::Activity);
                activity = false;
                queue_from = end;
            }
            if matches!(row.role, Role::Tool | Role::Reasoning) {
                if compact_tools && row.tool_span.is_some() {
                    // The stored projection is valid only through the unchanged
                    // prefix. Recheck the seam on every live tail replacement.
                    at = tool_end.unwrap_or(at).clamp(at, end);
                    while at < end && self.rows[at - 1].continues_tool_run(&self.rows[at]) {
                        at += 1;
                    }
                    // Summaries alone are not a disclosure. A clipped summary
                    // with an authoritative chain key has a call off screen.
                    if at > start + 1 && !self.rows.range(start..at).any(|member| {
                        matches!(member.role, Role::Tool)
                            || member.tool_layout.as_ref().is_some_and(|layout| layout.chain.is_some())
                    }) {
                        for n in start..at {
                            emit(Row::tools(n..n + 1));
                        }
                        continue;
                    }
                } else if compact_tools
                    && let Some(id) = run_key(row)
                {
                    // The preceding projection certified these first members
                    // inside the unchanged archive. Test the live seam anew.
                    let certified = tool_end.unwrap_or(at).clamp(at, end);
                    let last = if certified == at { row } else { &self.rows[certified - 1] };
                    at = certified;
                    let same_chain = |next: &Message| next.tool_span.is_none() && run_key(next).as_ref() == Some(&id);
                    if at < end && last.turn.is_none() {
                        let next = &self.rows[at];
                        if same_chain(next) {
                            at += 1;
                            // Singletons and two-member groups need no range
                            // setup. Walk longer groups through the deque's
                            // slices, without repeatedly indexing the row just
                            // consumed or redoing its wraparound calculation.
                            if at < end && next.turn.is_none() {
                                for next in self.rows.range(at..end) {
                                    if !same_chain(next) {
                                        break;
                                    }
                                    at += 1;
                                    if next.turn.is_some() {
                                        break;
                                    }
                                }
                            }
                        }
                    }
                }
                emit(Row::tools(start..at));
            } else {
                emit(Row::Message(start));
            }
        }
        if activity {
            emit(Row::Activity)
        }
    }
}
#[derive(PartialEq, Eq)]
enum RunKey<'a> {
    Desktop(&'a str),
    LinkedChildren(uuid::Uuid),
}

fn run_key(row: &Message) -> Option<RunKey<'_>> {
    if !matches!(row.role, Role::Tool | Role::Reasoning) {
        return None;
    }
    if row.tool_layout.is_none() && matches!(row.role, Role::Tool) && row.tool_name.is_none()
        && let Some(link) = row.child.as_ref().filter(|link| !link.watch.is_nil())
    {
        return Some(RunKey::LinkedChildren(link.watch));
    }
    // A one-member page has no layout key. Its unique ID can still own a
    // continuation prepended from the archive, without touching the live row.
    Some(RunKey::Desktop(tool_chain(row)))
}

pub(crate) fn tool_chain(first: &Message) -> &str {
    first
        .tool_layout
        .as_ref()
        .and_then(|layout| layout.chain.as_deref())
        .unwrap_or(&first.id)
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
pub enum ToolStatus {
    #[default]
    Done,
    Interrupted,
    Failed,
    WaitingApproval,
    Running,
}
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) struct ToolGroup {
    pub status: ToolStatus,
    pub reasoning: usize,
    // The header only distinguishes none, some and all. Don't store a
    // machine-word count in every projected row just for those two tests.
    included: bool,
    excluded: bool,
}

#[derive(Clone, Debug)]
pub enum Row {
    Earlier,
    Message(usize),
    Tools(std::ops::Range<usize>, OnceCell<ToolGroup>),
    Activity,
}
impl PartialEq for Row {
    fn eq(&self, other: &Self) -> bool {
        match (self, other) {
            (Self::Earlier, Self::Earlier) | (Self::Activity, Self::Activity) => true,
            (Self::Message(a), Self::Message(b)) => a == b,
            // A row is reused only when the projector proves its raw range
            // is stable. The lazily cached presentation is not row identity.
            (Self::Tools(a, _), Self::Tools(b, _)) => a == b,
            _ => false,
        }
    }
}
impl Row {
    fn tools(range: std::ops::Range<usize>) -> Self {
        Self::Tools(range, OnceCell::new())
    }

    pub(crate) fn first_raw(&self) -> Option<usize> {
        match self {
            Self::Message(raw) => Some(*raw),
            Self::Tools(range, _) => Some(range.start),
            Self::Earlier | Self::Activity => None,
        }
    }

    pub fn key<'a>(&self, thread: &'a Thread) -> &'a str {
        match self {
            Self::Earlier => "@earlier",
            Self::Activity => "@activity",
            Self::Message(n) => &thread.rows[*n].id,
            Self::Tools(range, _) => &thread.rows[range.start].id,
        }
    }
}
fn replace_virtual_rows(
    thread: &Thread, items: &mut Vec<Row>, stable: usize, had_activity: bool, compact_tools: bool,
) -> usize {
    if stable == 0 {
        // Even a fully replaced window can reuse the list allocation.
        items.clear();
        thread.for_each_display_row_from(0, thread.thinking(), compact_tools, None, |row| items.push(row));
        compact_projection(items);
        return 0;
    }

    let activity = thread.thinking();
    let earlier = thread.has_earlier_row();
    let mut project_boundary = stable;
    let before_activity = if had_activity {
        // The status row is normally just before the live queue (or at
        // the end). Search backwards and never skip across it: its new
        // position can change when the refreshed tail changes.
        // Bound the probe; an unusually early status row keeps the fallback.
        let start = items.len().saturating_sub(128);
        items[start..]
            .iter()
            .rposition(|row| matches!(row, Row::Activity))
            .map_or(0, |index| start + index)
    } else if activity && thread.activity_may_precede(stable) {
        // Find the first queue anew, but a new activity row cannot move
        // ahead of the first possible queued item in the unchanged archive.
        // For a short prefix the full rebuild remains the cheaper path.
        let possible = thread.activity_not_before();
        if possible >= 512 {
            project_boundary = possible;
            items.len()
        } else {
            0
        }
    } else {
        items.len()
    };
    let (mut count, raw, preserved_tool_end) =
        if before_activity > 0 && matches!(items.first(), Some(Row::Earlier)) == earlier {
            // Reproject the boundary row: a fresh tail can extend a tool
            // group that previously ended at the archive boundary.
            let prefix = &items[..before_activity];
            let first = prefix.partition_point(|row| match row {
                Row::Earlier => true,
                Row::Message(index) => *index + 1 < project_boundary,
                Row::Tools(range, _) => range.end < project_boundary,
                Row::Activity => false,
            });
            // If the old Activity cuts off a fully stable prefix, none of
            // those earlier rows can acquire a queue marker. Revisit its
            // last content row just like any other boundary, not raw zero.
            let first = if had_activity && first == prefix.len()
                && (first >= 512 || prefix.last().is_some_and(|row| matches!(row, Row::Tools(range, _) if range.len() >= 512)))
            {
                first - 1
            } else {
                first
            };
            // Several independent summaries may gain their first call in
            // the new suffix. Revisit the whole contiguous candidate, not
            // just the last previously unfolded summary.
            let mut first = first;
            if compact_tools {
                while first > 0 && let Some(Row::Tools(range, _)) = prefix.get(first)
                    && range.len() == 1 && range.start > 0
                    && thread.rows[range.start - 1].continues_tool_run(&thread.rows[range.start])
                {
                    first -= 1;
                }
            }
            match prefix.get(first) {
                Some(Row::Message(raw)) if *raw > 0 => (first, *raw, None),
                Some(Row::Tools(range, _)) => (
                    if range.start == 0 { 0 } else { first },
                    range.start,
                    Some(range.end.min(project_boundary)).filter(|&end| end > range.start),
                ),
                _ => (0, 0, None),
            }
        } else {
            (0, 0, None)
        };
    let mut prefix = count;
    thread.for_each_display_row_from(raw, activity, compact_tools, preserved_tool_end, |row| {
        if let Some(old) = items.get_mut(count) {
            if prefix == count
                && *old == row
                && match &row {
                    Row::Earlier => true,
                    Row::Message(index) => *index < stable,
                    Row::Tools(range, _) => range.end <= stable,
                    Row::Activity => false,
                }
            {
                prefix += 1;
            } else {
                *old = row;
            }
        } else {
            items.push(row);
        }
        count += 1;
    });
    items.truncate(count);
    compact_projection(items);
    prefix
}

fn compact_projection(items: &mut Vec<Row>) {
    // A reset or an anchor rewind can retire most of a long projection.
    if items.capacity() > items.len().saturating_mul(2).max(256) {
        *items = std::mem::take(items).into_boxed_slice().into_vec();
    }
}
fn candidate(
    thread: &Thread, items: &mut Vec<Row>, stable: usize, had_activity: bool, compact_tools: bool,
) -> usize {
    if stable == 0 {
        // Even a fully replaced window can reuse the list allocation.
        items.clear();
        thread.for_each_display_row_from(0, thread.thinking(), compact_tools, None, |row| items.push(row));
        compact_projection(items);
        return 0;
    }

    let activity = thread.thinking();
    let earlier = thread.has_earlier_row();
    // A complete stable snapshot with no Activity cannot move a raw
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
    let mut project_boundary = stable;
    let before_activity = if had_activity {
        // The status row is normally just before the live queue (or at
        // the end). Search backwards and never skip across it: its new
        // position can change when the refreshed tail changes.
        // Bound the probe; an unusually early status row keeps the fallback.
        let start = items.len().saturating_sub(128);
        items[start..]
            .iter()
            .rposition(|row| matches!(row, Row::Activity))
            .map_or(0, |index| start + index)
    } else if activity && thread.activity_may_precede(stable) {
        // Find the first queue anew, but a new activity row cannot move
        // ahead of the first possible queued item in the unchanged archive.
        // For a short prefix the full rebuild remains the cheaper path.
        let possible = thread.activity_not_before();
        if possible >= 512 {
            project_boundary = possible;
            items.len()
        } else {
            0
        }
    } else {
        items.len()
    };
    let (mut count, raw, preserved_tool_end) =
        if before_activity > 0 && matches!(items.first(), Some(Row::Earlier)) == earlier {
            // Reproject the boundary row: a fresh tail can extend a tool
            // group that previously ended at the archive boundary.
            let prefix = &items[..before_activity];
            let first = prefix.partition_point(|row| match row {
                Row::Earlier => true,
                Row::Message(index) => *index + 1 < project_boundary,
                Row::Tools(range, _) => range.end < project_boundary,
                Row::Activity => false,
            });
            // If the old Activity cuts off a fully stable prefix, none of
            // those earlier rows can acquire a queue marker. Revisit its
            // last content row just like any other boundary, not raw zero.
            let first = if had_activity && first == prefix.len()
                && (first >= 512 || prefix.last().is_some_and(|row| matches!(row, Row::Tools(range, _) if range.len() >= 512)))
            {
                first - 1
            } else {
                first
            };
            // Several independent summaries may gain their first call in
            // the new suffix. Revisit the whole contiguous candidate, not
            // just the last previously unfolded summary.
            let mut first = first;
            if compact_tools {
                while first > 0 && let Some(Row::Tools(range, _)) = prefix.get(first)
                    && range.len() == 1 && range.start > 0
                    && thread.rows[range.start - 1].continues_tool_run(&thread.rows[range.start])
                {
                    first -= 1;
                }
            }
            match prefix.get(first) {
                Some(Row::Message(raw)) if *raw > 0 => (first, *raw, None),
                Some(Row::Tools(range, _)) => (
                    if range.start == 0 { 0 } else { first },
                    range.start,
                    Some(range.end.min(project_boundary)).filter(|&end| end > range.start),
                ),
                _ => (0, 0, None),
            }
        } else {
            (0, 0, None)
        };
    let mut prefix = count;
    thread.for_each_display_row_from(raw, activity, compact_tools, preserved_tool_end, |row| {
        if let Some(old) = items.get_mut(count) {
            if prefix == count
                && *old == row
                && match &row {
                    Row::Earlier => true,
                    Row::Message(index) => *index < stable,
                    Row::Tools(range, _) => range.end <= stable,
                    Row::Activity => false,
                }
            {
                prefix += 1;
            } else {
                *old = row;
            }
        } else {
            items.push(row);
        }
        count += 1;
    });
    items.truncate(count);
    compact_projection(items);
    prefix
}
fn next(s:&mut u64)->u64{*s^=*s<<13;*s^=*s>>7;*s^=*s<<17;*s}
fn row(i:usize,mode:usize)->Message{
 let role=if mode==0 {Role::User}else{match (i+mode)%11{0|1|2=>Role::Tool,3|4=>Role::Reasoning,5=>Role::Assistant,_=>Role::User}};
 let tool=matches!(role,Role::Tool|Role::Reasoning);
 let modern=mode%3==0;let legacy=mode%3==1;
 Message{id:if mode%7==0&&mode!=0&&i%31==0{format!("queued-{i}")}else{format!("row-{i}")},role,
  tool_span:(tool&&modern).then_some(i..i+1),prefix:(i%17==0&&mode>0).then_some(()),turn:(i%19==0&&mode>0).then_some(()),tool_layout:(tool&&(modern||legacy)).then(||Layout{chain:Some(format!("group-{}",i/11))}),tool_name:None,child:None}
}
fn thread(first:usize,len:usize,start:usize,mode:usize,thinking:bool,earlier:bool)->Thread{
 let rows:VecDeque<_>=(first..first+len).map(|i|row(i,mode)).collect();
 let first_archived_queue=rows.iter().take(start).position(|r|r.id.starts_with("queued-"));
 Thread{rows,start,first_archived_queue,earlier,thinking,clipped:false}
}
fn project(t:&Thread,compact:bool)->Vec<Row>{let mut result=Vec::new();t.for_each_display_row_from(0,t.thinking(),compact,None,|r|result.push(r));result}
fn set_memos(rows:&mut [Row]){for(i,r)in rows.iter_mut().enumerate(){if let Row::Tools(_,memo)=r{let _=memo.set(ToolGroup{reasoning:i,status:ToolStatus::Done,included:true,excluded:false});}}}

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
