from pathlib import Path
for side in ('A','B'):
    p=Path(side)
    history=(p/'src/ui/chat/history.rs').read_text()
    context=(p/'src/ui/chat/history/context.rs').read_text()
    constants=history[history.index("const PAGE_ROWS"):history.index("#[derive(Default)]")]
    trim=history[history.index("/// A context seek already counted"):history.index("impl History {")]
    context_methods=context[context.index("pub(super) struct ContextSeek"):context.index("#[cfg(test)]")]
    typed='''use std::ops::Range;
use crate::{HistoryRange,ScrollTarget};
'''
    adapter='''
pub(super) fn check(pages: &[Vec<usize>], older: bool, visible: Range<usize>) -> (usize, Vec<Range<usize>>, Vec<u8>) {
    let direction = if older { Direction::Older } else { Direction::Newer };
    let (range,target)=if older {
        (HistoryRange{start:300,rows:200,total:600},ScrollTarget{row:300,fraction:0.25})
    } else {
        (HistoryRange{start:0,rows:200,total:900},ScrollTarget{row:199,fraction:0.25})
    };
    let mut seek=context::ContextSeek::new(target);
    let probes=std::rc::Rc::new(std::cell::Cell::new(0));
    let mut trims=Vec::new();
    let mut outcomes=Vec::new();
    for batch in pages {
        let entries:Vec<_>=batch.iter().map(|&bytes|crate::transcript::Entry::new(bytes,probes.clone())).collect();
        let charged=seek.loaded(&entries);
        let n=220.max(batch.len());
        trims.push(trim_range(n,direction,visible.clone(),Some(charged),|row|{
            let local=if older {row} else {n-1-row};
            batch.get(local).copied().unwrap_or(33)
        }));
        outcomes.push(match seek.step_for_test(&entries,range){
            context::ContextStep::Complete=>0,
            context::ContextStep::Load(Direction::Older)=>1,
            context::ContextStep::Load(Direction::Newer)=>2,
            context::ContextStep::RowStart(target) if target.fraction==0.=>3,
            context::ContextStep::RowStart(_)=>4,
        })
    }
    (probes.get(),trims,outcomes)
}
'''
    wrapper='''impl ContextSeek {
        pub(super) fn step_for_test(&self, entries: &[crate::transcript::Entry], range: HistoryRange) -> ContextStep {self.step(entries,range,false)}
    }
'''
    imports="mod context { use super::{CACHE_ROWS,CACHE_BYTES,ChargedRows,Direction,HistoryRange,ScrollTarget,seek_context};\n"
    (p/'exact.rs').write_text(typed+constants+trim+imports+context_methods+wrapper+"}\n"+adapter)
