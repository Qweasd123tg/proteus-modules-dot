from pathlib import Path
for side in 'AB':
    raw=(Path(side)/'src/ui/chat/activity_dock.rs').read_text()
    exact='type EntityId = usize;\ntype SharedString = String;\n'+raw[raw.index('#[derive(Clone, Debug, PartialEq, Eq)]'):raw.index('struct Activity {')]+raw[raw.index('#[cfg(test)]\nmod tests'):]+'''\n
pub(super) fn run(
    before: Vec<ActivityId>,
    next: Vec<ActivityId>,
    selected: Option<ActivityId>,
    via_render: bool,
) -> (Option<ActivityId>, Option<ActivityId>, Vec<ActivityId>) {
    let mut state = DockState { live: before, selected };
    if via_render {
        state.sync_rendered(next.iter());
    } else {
        state.sync(next);
    }
    (state.selected.clone(), state.pending_target(), state.live)
}
'''
    (Path(side)/'exact.rs').write_text(exact)
    measure=exact.replace('Clone, Debug, PartialEq, Eq','Clone, Debug, Eq',1)+'''
std::thread_local! { static COMPARISONS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) }; }
impl PartialEq for ActivityId {
    fn eq(&self, other: &Self) -> bool {
        COMPARISONS.with(|counter| counter.set(counter.get()+1));
        match (self, other) {
            (Self::Approval(a), Self::Approval(b)) | (Self::Question(a), Self::Question(b)) => a == b,
            (Self::Extension(a), Self::Extension(b)) => a == b,
            _ => false
        }
    }
}
pub(super) fn check_calls(n:usize,render:bool) -> usize {
    let previous:Vec<_>=(0..n).map(|i| ActivityId::Approval(i.to_string())).collect();
    let selected=Some(previous[0].clone());
    let mut next=previous.clone();
    next.push(ActivityId::Extension("new-contribution"));
    let mut state=DockState{live:previous,selected:selected.clone()};
    COMPARISONS.with(|counter|counter.set(0));
    if render {state.sync_rendered(next.iter())} else {state.sync(next)};
    let comparisons=COMPARISONS.with(std::cell::Cell::get);
    assert_eq!(state.selected,selected);
    comparisons
}
'''
    (Path(side)/'instrumented.rs').write_text(measure)
