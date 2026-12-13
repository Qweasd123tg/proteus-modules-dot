//! Source template, assembled by verify.py. No GPUI application or real process.
#![allow(dead_code, unused_imports)]
use declarative::protocol::SurfaceKind;
use runtime::{Runtime, action, make, views};
use std::{
    any::Any,
    cell::RefCell,
    collections::{HashMap, VecDeque},
    marker::PhantomData,
    rc::{Rc, Weak},
};
mod declarative {
    pub mod protocol {
        /*kind*/
    }
}
type EntityId = usize;
trait Global {}
struct Entity<T>(EntityId, Rc<RefCell<T>>);
struct WeakEntity<T>(EntityId, Weak<RefCell<T>>);
struct Context<'a, T>(&'a mut App, PhantomData<T>);
impl<T> std::ops::Deref for Context<'_, T> {
    type Target = App;
    fn deref(&self) -> &App {
        self.0
    }
}
impl<T> std::ops::DerefMut for Context<'_, T> {
    fn deref_mut(&mut self) -> &mut App {
        self.0
    }
}
impl<T> Entity<T> {
    fn entity_id(&self) -> usize {
        self.0
    }
    fn downgrade(&self) -> WeakEntity<T> {
        WeakEntity(self.0, Rc::downgrade(&self.1))
    }
    fn update<R>(&self, cx: &mut App, update: impl FnOnce(&mut T, &mut Context<T>) -> R) -> R {
        record(Action::Visit(self.0));
        update(&mut self.1.borrow_mut(), &mut Context(cx, PhantomData))
    }
}
impl<T> WeakEntity<T> {
    fn upgrade(&self) -> Option<Entity<T>> {
        Some(Entity(self.0, self.1.upgrade()?))
    }
}
#[derive(Debug, Copy, Clone, PartialEq, Eq, PartialOrd, Ord)]
enum Action {
    Generation,
    Height,
    Visit(usize),
    Render(usize, usize),
}
thread_local! {static LOG: RefCell<Vec<Action>> = const {RefCell::new(vec![])};}
fn record(a: Action) {
    LOG.with(|l| l.borrow_mut().push(a));
}
fn take_log() -> Vec<Action> {
    LOG.with(|l| std::mem::take(&mut *l.borrow_mut()))
}
enum Effect {
    Defer { callback: Box<dyn FnOnce(&mut App)> },
}
#[derive(Default)]
struct App {
    live: Option<LiveRuntimes>,
    queue: VecDeque<Effect>,
}
impl App {
    fn try_global<T: Global + 'static>(&self) -> Option<&T> {
        (self.live.as_ref()? as &dyn Any).downcast_ref()
    }
    fn default_global<T: Global + 'static>(&mut self) -> &mut T {
        (self.live.get_or_insert_with(Default::default) as &mut dyn Any)
            .downcast_mut()
            .unwrap()
    }
    fn push_effect(&mut self, effect: Effect) {
        self.queue.push_back(effect);
    }
    /*defer*/
    fn drain(&mut self) {
        let Effect::Defer { callback } = self.queue.pop_front().unwrap();
        callback(self);
        assert!(self.queue.is_empty());
    }
}
mod ui {
    pub mod chat {
        pub fn invalidate_height_cache() {
            crate::record(crate::Action::Height);
        }
    }
    pub mod extensions {
        pub fn bump_render_generation(_: &mut crate::App) {
            crate::record(crate::Action::Generation);
        }
    }
}
/*registry*/
mod runtime {
    use super::{
        Action, App, Context, Entity, HashMap, PhantomData, Rc, RefCell, SurfaceKind, record,
    };
    struct Manifest {
        id: String,
    }
    struct Installed {
        manifest: Manifest,
    }
    struct Attached {
        surface: SurfaceKind,
    }
    pub(super) struct Runtime {
        extension: &'static Installed,
        process: Option<()>,
        views: HashMap<String, Attached>,
        id: usize,
    }
    enum Signal {
        Message(Incoming),
    }
    enum Incoming {
        InvalidateSurfaces {},
        InvalidateContent {},
    }
    pub(super) fn make(id: usize, owner: &'static str, mask: u8, on: bool) -> Entity<Runtime> {
        static A: std::sync::OnceLock<Installed> = std::sync::OnceLock::new();
        static B: std::sync::OnceLock<Installed> = std::sync::OnceLock::new();
        let slot = if owner == "A" { &A } else { &B };
        let extension = slot.get_or_init(|| Installed {
            manifest: Manifest {
                id: owner.to_owned(),
            },
        });
        assert_eq!(extension.manifest.id, owner);
        let entity = Entity(
            id,
            Rc::new(RefCell::new(Runtime {
                extension,
                process: None,
                id,
                views: HashMap::new(),
            })),
        );
        views(&entity, mask, on);
        entity
    }
    pub(super) fn views(entity: &Entity<Runtime>, mask: u8, on: bool) {
        use SurfaceKind::*;
        let mut rt = entity.1.borrow_mut();
        rt.process = on.then_some(());
        rt.views.clear();
        for (idx, surface) in [Content, Preview, Badge, Popup, Panel, Page, Document]
            .into_iter()
            .enumerate()
        {
            if mask & (1 << idx) != 0 {
                for copy in 0..2 {
                    rt.views
                        .insert((2 * idx + copy).to_string(), Attached { surface });
                }
            }
        }
    }
    pub(super) fn action(entity: &Entity<Runtime>, cx: &mut App, wide: bool) {
        // Keep the originating runtime borrowed while dispatching the message.
        let sig = if wide {
            Incoming::InvalidateSurfaces {}
        } else {
            Incoming::InvalidateContent {}
        };
        entity
            .1
            .borrow_mut()
            .receive(Signal::Message(sig), &mut Context(cx, PhantomData));
    }
    impl Runtime {
        /*extension_id*/
        fn render(&mut self, view: &str, _: &mut Context<Self>) {
            record(Action::Render(self.id, view.parse().unwrap()));
        }
        fn receive(&mut self, sig: Signal, cx: &mut Context<Self>) {
            match sig {
                /*signals*/
            }
        }
    }
    mod invalidation {
        /*invalidation*/
    }
}
#[test]
fn no_registered_runtime_still_invalidates_caches_later() {
    let mut app = App::default();
    let sender = make(1, "A", 127, true);
    for wide in [false, true] {
        action(&sender, &mut app, wide);
        assert!(take_log().is_empty());
        assert_eq!(app.queue.len(), 1);
        app.drain();
        assert_eq!(take_log(), [Action::Generation, Action::Height]);
    }
}
fn expect(out: &mut Vec<Action>, id: usize, mask: u8, started: bool, wide: bool) {
    out.push(Action::Visit(id));
    if !started {
        return;
    }
    // Independent table: IDs 0..1 Content, 2..9 derived, 10..13 are Page/Document.
    for v in 0..(if wide { 10 } else { 2 }) {
        if mask & (1 << (v / 2)) != 0 {
            out.push(Action::Render(id, v));
        }
    }
}
#[test]
fn two_deferred_messages_use_one_view_filter_with_distinct_scopes() {
    use std::io::Write;
    let mut report = std::io::BufWriter::new(std::fs::File::create("updates.txt").unwrap());
    let (mut cases, mut visits, mut renders) = (0, 0, 0);
    for mask in 0u8..128 {
        for started in [false, true] {
            for wide in [false, true] {
                for phase in 0..4 {
                    let mut app = App::default();
                    let sender = make(1, "A", mask, true);
                    let mut peer = Some(make(2, "A", 127, true));
                    let other = make(3, "B", 127, true);
                    let stale = make(4, "A", 127, true);
                    let late = make(5, "A", mask, true);
                    register_runtime("A", &sender, &mut app);
                    register_runtime("A", &sender, &mut app);
                    register_runtime("A", peer.as_ref().unwrap(), &mut app);
                    register_runtime("B", &other, &mut app);
                    register_runtime("A", &stale, &mut app);
                    drop(stale);
                    action(&sender, &mut app, wide);
                    assert!(take_log().is_empty());
                    assert_eq!(app.queue.len(), 1);
                    // Snapshot live recipients and mounted views only after the signal.
                    let chosen = if phase == 3 { 127 ^ mask } else { mask };
                    views(&sender, chosen, started);
                    match phase {
                        0 => (),
                        1 => {
                            drop(peer.take());
                            register_runtime("A", &late, &mut app);
                        }
                        2 => app.live = None,
                        3 => views(peer.as_ref().unwrap(), mask, false),
                        _ => unreachable!(),
                    }
                    app.drain();
                    let mut actual = take_log();
                    assert_eq!(&actual[..2], &[Action::Generation, Action::Height]);
                    let mut expected = vec![];
                    if phase != 2 {
                        expect(&mut expected, 1, chosen, started, wide);
                        if phase == 1 {
                            expect(&mut expected, 5, mask, true, wide);
                        } else {
                            expect(&mut expected, 2, 127, phase != 3, wide);
                        }
                    }
                    actual.drain(..2);
                    let mut last = 0;
                    for a in &actual {
                        match *a {
                            Action::Visit(id) => {
                                visits += 1;
                                last = id;
                            }
                            Action::Render(id, view) => {
                                renders += 1;
                                assert_eq!(last, id);
                                assert!(view < 10);
                            }
                            _ => panic!("extra cache event"),
                        }
                    }
                    // Independent HashMaps have no cross-run iteration-order guarantee.
                    expected.sort();
                    actual.sort();
                    assert_eq!(actual, expected);
                    writeln!(report, "{mask} {started} {wide} {phase} {actual:?}").unwrap();
                    cases += 1;
                }
            }
        }
    }
    report.flush().unwrap();
    println!("cases={cases} visits={visits} renders={renders}");
    assert_eq!(cases, 2048);
    assert_eq!(visits, 3072);
}
