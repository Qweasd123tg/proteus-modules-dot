//! Source-linked isolated GPUI flat dispatch hit-test phase, 0e287 + candidate V3.
//! Reduced fixture Window/Frame shells; exact data types, comparison/arithmetic,
//! hit-test functions, projected SurfaceInput and dispatch helper below.
//! All the real Window listener, draw, popup and GPU behavior is deliberately
//! excluded from timing and separately requires the full vendor native tests.
#![allow(dead_code, unused_imports, private_interfaces)]
mod geometry {
    use std::{cmp, fmt::{self, Debug, Display}, ops::Add};
    // Omit only unrelated GPUI/serde/schema/refinement/hash/operator derives.
    // The actual Add and Sub macros remain pinned derive_more 2.1.1.
    #[derive(Clone, Copy, Default, derive_more::Add, derive_more::Sub, PartialEq)]
#[repr(transparent)]
pub struct Pixels(pub(crate) f32);
impl Display for Pixels {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}px", self.0)
    }
}

impl Debug for Pixels {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        Display::fmt(self, f)
    }
}
impl Eq for Pixels {}

impl PartialOrd for Pixels {
    fn partial_cmp(&self, other: &Self) -> Option<cmp::Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for Pixels {
    fn cmp(&self, other: &Self) -> cmp::Ordering {
        self.0
            .partial_cmp(&other.0)
            .unwrap_or_else(|| self.0.total_cmp(&other.0))
    }
}

    #[derive(Copy, Debug, Default, PartialEq, Eq)]
#[repr(C)]
pub struct Point<T: Clone + Debug + Default + PartialEq> {
    /// The x coordinate of the point.
    pub x: T,
    /// The y coordinate of the point.
    pub y: T,
}
impl<T: Clone + Debug + Default + PartialEq> Clone for Point<T> {
    fn clone(&self) -> Self {
        Self {
            x: self.x.clone(),
            y: self.y.clone(),
        }
    }
}

    #[derive(Clone, Copy, Default, PartialEq)]
#[repr(C)]
pub struct Size<T: Clone + Debug + Default + PartialEq> {
    /// The width component of the size.
    pub width: T,
    /// The height component of the size.
    pub height: T,
}
impl<T> Eq for Size<T> where T: Eq + Clone + Debug + Default + PartialEq {}

impl<T> Debug for Size<T>
where
    T: Clone + Debug + Default + PartialEq,
{
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "Size {{ {:?} × {:?} }}", self.width, self.height)
    }
}

    #[derive(Copy, Clone, Default, Debug, Eq, PartialEq)]
#[repr(C)]
pub struct Bounds<T: Clone + Debug + Default + PartialEq> {
    /// The origin point of this area.
    pub origin: Point<T>,
    /// The size of the rectangle.
    pub size: Size<T>,
}


impl<T> Bounds<T>
where
    T: Add<T, Output = T> + PartialOrd + Clone + Debug + Default + PartialEq,
{
    pub fn contains(&self, point: &Point<T>) -> bool {
        point.x >= self.origin.x
            && point.x < self.origin.x.clone() + self.size.width.clone()
            && point.y >= self.origin.y
            && point.y < self.origin.y.clone() + self.size.height.clone()
    }
}
    pub fn point(x: f32, y: f32) -> Point<Pixels> {
        Point { x: Pixels(x), y: Pixels(y) }
    }
    pub fn rect(x: f32, y: f32, w: f32, h: f32) -> Bounds<Pixels> {
        Bounds { origin: point(x, y), size: Size { width: Pixels(w), height: Pixels(h) } }
    }
}

use geometry::{Bounds, Pixels, Point, point, rect};
use std::{hint::black_box, time::Instant};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Shape { Sparse, ClipMiss, ScrollBlock, Spill, TopBlock, Native, Fractional, Depth255, Depth256, Depth257, PartialTop }
#[derive(Clone, Copy, Debug)]
enum Pattern { Burst, Warm, Moved, Churn, Mixed, Outside, Exit, NonFinite, FractionalEdge, NativeMissWarm }
#[derive(Clone, Copy)]
struct Case { name: &'static str, rows: usize, shape: Shape, pattern: Pattern, repeats: usize }
#[derive(Clone, Copy)]
struct Step { position: Point<Pixels>, outside: bool, replace_frame: bool }

#[derive(Debug, PartialEq, Eq)]
struct Snapshot { ids: Vec<u64>, hover_hitbox_count: usize }
fn row(case: &Case, i: usize, shifted: bool) -> (Bounds<Pixels>, Bounds<Pixels>, u8) {
    let clip = rect(0., 0., 100., 400.);
    let shift = if shifted { 20. } else { 0. };
    let sparse = rect(0., 20. * i as f32 + shift, 100., 18.);
    match case.shape {
        Shape::Sparse | Shape::Native => (sparse, clip, 0),
        Shape::Fractional => (
            rect(0.125, 19.75 * i as f32 + shift + 0.25, 99.375, 18.5),
            rect(0.375, 0.5, 98.875, 400.125),
            0,
        ),
        Shape::ClipMiss => (
            rect(0., shift, 100., 18.),
            if i == 0 { clip } else { rect(0., 500., 100., 400.) },
            0,
        ),
        Shape::ScrollBlock => {
            if i < 12 {
                (rect(0., shift, 100., 18.), clip,
                    if i == 1 { 1 } else if i == 10 { 2 } else { 0 })
            } else { (sparse, clip, 0) }
        }
        Shape::Spill => (rect(0., shift, 100., 18.), clip, 0),
        Shape::TopBlock if i + 1 == case.rows => (clip, clip, 1),
        Shape::TopBlock => (sparse, clip, 0),
        Shape::Depth255 | Shape::Depth256 | Shape::Depth257 => {
            let depth = match case.shape {
                Shape::Depth255 => 255,
                Shape::Depth256 => 256,
                Shape::Depth257 => 257,
                _ => unreachable!(),
            };
            if i + depth == case.rows { (clip, clip, 1) } else { (sparse, clip, 0) }
        }
        Shape::PartialTop if i + 1 == case.rows => (rect(0., 0., 100., 10.), clip, 1),
        Shape::PartialTop => (sparse, clip, 0),
    }
}

fn steps(pattern: Pattern) -> [Step; 18] {
    std::array::from_fn(|i| {
        let a = point(8., 2.);
        let b = point(12., 22.);
        let (position, outside, replace_frame) = match pattern {
            Pattern::Burst => (a, false, i == 0),
            Pattern::Warm => (a, false, false),
            Pattern::NativeMissWarm => (b, false, false),
            Pattern::Moved => (if i % 2 == 0 { a } else { b }, false, false),
            Pattern::Churn => (a, false, true),
            Pattern::Mixed => (if i / 3 % 2 == 0 { a } else { b }, false, i == 0),
            Pattern::Outside => (a, true, false),
            Pattern::Exit => (a, i % 3 == 1, false),
            Pattern::FractionalEdge => {
                let below = |at: f32| f32::from_bits(at.to_bits() - 1);
                let position = match i / 2 {
                    0 => point(0.375, 0.5),
                    1 => point(below(0.375), 0.5),
                    2 => point(99.25, 0.5),
                    3 => point(below(99.25), 0.5),
                    4 => point(0.5, 18.75),
                    5 => point(0.5, below(18.75)),
                    6 => point(0.5, below(0.5)),
                    7 => point(0.5, 19.75),
                    _ => point(0.5, 20.0),
                };
                (position, false, false)
            }
            Pattern::NonFinite => (
                match i % 6 {
                    0 => point(0., 2.),
                    1 => point(-0., 2.),
                    2 => point(f32::NAN, 2.),
                    3 => point(f32::INFINITY, 2.),
                    4 => point(f32::NEG_INFINITY, 2.),
                    _ => a,
                }, false, false),
        };
        Step { position, outside, replace_frame }
    })
}

fn cpu_ns() -> u64 {
    let t = rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);
    assert!(t.tv_sec >= 0 && (0..1_000_000_000).contains(&t.tv_nsec));
    t.tv_sec as u64 * 1_000_000_000 + t.tv_nsec as u64
}

mod before {
    use super::*;
    pub(crate) mod window {
        use super::*;
        use smallvec::SmallVec;
        use derive_more::Deref;
        use std::fmt::Debug;
#[derive(Default, Eq, PartialEq)]
pub(crate) struct HitTest {
    pub(crate) ids: SmallVec<[HitboxId; 8]>,
    pub(crate) hover_hitbox_count: usize,
}
#[derive(Copy, Clone, Debug, Eq, PartialEq, Hash)]
pub struct HitboxId(u64);
/// Tests the clipped vertical axis first, so a point off the row doesn't
/// need the horizontal intersection. Keep the same rounded, half-open
/// extent as `intersect(...).contains(...)` at fractional clip edges.
#[inline]
fn hitbox_contains(
    bounds: &Bounds<Pixels>,
    mask: &Bounds<Pixels>,
    position: Point<Pixels>,
) -> bool {
    let contains_axis = |at, a, a_size, b, b_size| {
        let start = if a > b { a } else { b };
        if at < start {
            return false;
        }
        let a_end = a + a_size;
        let b_end = b + b_size;
        let end = if a_end < b_end { a_end } else { b_end };
        let end = if end > start { end } else { start };
        at < start + (end - start)
    };

    contains_axis(
        position.y,
        bounds.origin.y,
        bounds.size.height,
        mask.origin.y,
        mask.size.height,
    ) && contains_axis(
        position.x,
        bounds.origin.x,
        bounds.size.width,
        mask.origin.x,
        mask.size.width,
    )
}

/// Hit testing without native composition, separate from native surface ordering.
#[inline(never)]
fn hit_test_flat(hitboxes: &[Hitbox], position: Point<Pixels>) -> HitTest {
    let mut set_hover_hitbox_count = false;
    let mut hit_test = HitTest::default();
    for hitbox in hitboxes.iter().rev() {
        if hitbox_contains(&hitbox.bounds, &hitbox.content_mask.bounds, position) {
            hit_test.ids.push(hitbox.id);
            if !set_hover_hitbox_count && hitbox.behavior == HitboxBehavior::BlockMouseExceptScroll
            {
                hit_test.hover_hitbox_count = hit_test.ids.len();
                set_hover_hitbox_count = true;
            }
            if hitbox.behavior == HitboxBehavior::BlockMouse {
                break;
            }
        }
    }
    if !set_hover_hitbox_count {
        hit_test.hover_hitbox_count = hit_test.ids.len();
    }
    hit_test
}
#[derive(Clone, Debug, Deref)]
pub struct Hitbox {
    /// A unique identifier for the hitbox.
    pub id: HitboxId,
    /// The bounds of the hitbox.
    #[deref]
    pub bounds: Bounds<Pixels>,
    /// The content mask when the hitbox was inserted.
    pub content_mask: ContentMask<Pixels>,
    /// Flags that specify hitbox behavior.
    pub behavior: HitboxBehavior,
}
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub enum HitboxBehavior {
    /// Normal hitbox mouse behavior, doesn't affect mouse handling for other hitboxes.
    #[default]
    Normal,

    /// All hitboxes behind this hitbox will be ignored and so will have `hitbox.is_hovered() ==
    /// false` and `hitbox.should_handle_scroll() == false`. Typically for elements this causes
    /// skipping of all mouse events, hover styles, and tooltips. This flag is set by
    /// [`InteractiveElement::occlude`].
    ///
    /// For mouse handlers that check those hitboxes, this behaves the same as registering a
    /// bubble-phase handler for every mouse event type:
    ///
    /// ```ignore
    /// window.on_mouse_event(move |_: &EveryMouseEventTypeHere, phase, window, cx| {
    ///     if phase == DispatchPhase::Capture && hitbox.is_hovered(window) {
    ///         cx.stop_propagation();
    ///     }
    /// })
    /// ```
    ///
    /// This has effects beyond event handling - any use of hitbox checking, such as hover
    /// styles and tooltips. These other behaviors are the main point of this mechanism. An
    /// alternative might be to not affect mouse event handling - but this would allow
    /// inconsistent UI where clicks and moves interact with elements that are not considered to
    /// be hovered.
    BlockMouse,

    /// All hitboxes behind this hitbox will have `hitbox.is_hovered() == false`, even when
    /// `hitbox.should_handle_scroll() == true`. Typically for elements this causes all mouse
    /// interaction except scroll events to be ignored - see the documentation of
    /// [`Hitbox::is_hovered`] for details. This flag is set by
    /// [`InteractiveElement::block_mouse_except_scroll`].
    ///
    /// For mouse handlers that check those hitboxes, this behaves the same as registering a
    /// bubble-phase handler for every mouse event type **except** `ScrollEvent`:
    ///
    /// ```ignore
    /// window.on_mouse_event(move |_: &EveryMouseEventTypeExceptScroll, phase, window, cx| {
    ///     if phase == DispatchPhase::Bubble && hitbox.should_handle_scroll(window) {
    ///         cx.stop_propagation();
    ///     }
    /// })
    /// ```
    ///
    /// See the documentation of [`Hitbox::is_hovered`] for details of why `ScrollEvent` is
    /// handled differently than other mouse events. If also blocking these scroll events is
    /// desired, then a `cx.stop_propagation()` handler like the one above can be used.
    ///
    /// This has effects beyond event handling - this affects any use of `is_hovered`, such as
    /// hover styles and tooltips. These other behaviors are the main point of this mechanism.
    /// An alternative might be to not affect mouse event handling - but this would allow
    /// inconsistent UI where clicks and moves interact with elements that are not considered to
    /// be hovered.
    BlockMouseExceptScroll,
}
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
#[repr(C)]
pub struct ContentMask<P: Clone + Debug + Default + PartialEq> {
    /// The bounds
    pub bounds: Bounds<P>,
}


        impl HitTest {
            // Fixture observation only: no clone in timed path.
            fn snapshot(&self) -> Snapshot {
                Snapshot {
                    ids: self.ids.iter().map(|id| id.0).collect(),
                    hover_hitbox_count: self.hover_hitbox_count,
                }
            }
        }

        pub(crate) struct Frame {
            hitboxes: Vec<Hitbox>,
            pub(crate) fast_composition_input: super::fast::composition::SurfaceInput,
        }

        impl Frame {
    pub(crate) fn hit_test(&self, position: Point<Pixels>) -> HitTest {
        if let Some(hit_test) = crate::before::fast::composition::hit_test(self, position) {
            return hit_test;
        }
        if self.hitboxes.is_empty() {
            return HitTest::default();
        }
        hit_test_flat(&self.hitboxes, position)
    }

            fn fixture(case: &Case, shifted: bool) -> Self {
                let hitboxes: Vec<_> = (0..case.rows).map(|i| {
                    let (bounds, mask, behavior) = row(case, i, shifted);
                    Hitbox {
                        id: HitboxId(i as u64 + 1),
                        bounds,
                        content_mask: ContentMask { bounds: mask },
                        behavior: match behavior {
                            0 => HitboxBehavior::Normal,
                            1 => HitboxBehavior::BlockMouse,
                            2 => HitboxBehavior::BlockMouseExceptScroll,
                            _ => unreachable!(),
                        },
                    }
                }).collect();
                let fast_composition_input =
                    super::fast::composition::fixture(case, &hitboxes);
                Self { hitboxes, fast_composition_input }
            }
        }

        pub(crate) struct Window {
            rendered_frame: Frame,
            pub(crate) mouse_position: Point<Pixels>,
            mouse_hit_test: HitTest,
            pub(crate) fast_pointer_outside: bool,
        }

        impl Window {
    fn invalidate_dispatch_hit_test(&mut self) {}
    fn update_for_fixture(&mut self) {
        self.mouse_hit_test = crate::before::fast::pointer::hit_test(self, &self.rendered_frame);
    }

            fn fixture(case: &Case) -> Self {
                Self {
                    rendered_frame: Frame::fixture(case, false),
                    mouse_position: point(0., 0.),
                    mouse_hit_test: HitTest::default(),
                    fast_pointer_outside: false,
                }
            }
            fn step(&mut self, step: Step, next: &mut Frame) {
                if step.replace_frame {
                    std::mem::swap(&mut self.rendered_frame, next);
                    self.invalidate_dispatch_hit_test();
                }
                self.mouse_position = step.position;
                self.fast_pointer_outside = step.outside;
                self.update_for_fixture();
            }
        }

        pub(crate) fn parity(case: &Case) -> Vec<Snapshot> {
            let mut window = Window::fixture(case);
            let mut next = Frame::fixture(case, true);
            let mut snapshots = Vec::new();
            for _ in 0..4 {
                for step in steps(case.pattern) {
                    window.step(step, &mut next);
                    let expected = super::fast::pointer::hit_test(&window, &window.rendered_frame);
                    assert!(window.mouse_hit_test == expected);
                    snapshots.push(window.mouse_hit_test.snapshot());
                }
            }
            snapshots
        }

        pub(crate) fn sample(case: &Case) -> (f64, f64) {
            let mut window = Window::fixture(case);
            let mut next = Frame::fixture(case, true);
            let steps = steps(case.pattern);
            let c = cpu_ns();
            let w = Instant::now();
            for _ in 0..case.repeats {
                for &step in black_box(&steps) {
                    window.step(step, &mut next);
                    black_box(window.mouse_hit_test.ids.as_slice());
                    black_box(window.mouse_hit_test.hover_hitbox_count);
                }
            }
            let wall = w.elapsed().as_nanos();
            let cpu = cpu_ns() - c;
            let n = (case.repeats * steps.len()) as f64;
            (cpu as f64 / n, wall as f64 / n)
        }

        pub(crate) fn layout() -> [usize; 6] {
            [
                std::mem::size_of::<Pixels>(),
                std::mem::size_of::<Point<Pixels>>(),
                std::mem::size_of::<Bounds<Pixels>>(),
                std::mem::size_of::<Hitbox>(),
                std::mem::size_of::<HitTest>(),
                std::mem::size_of::<Window>(),
            ]
        }
    }

    pub(crate) mod fast {
        pub(crate) mod composition {
            use super::super::window::{Hitbox, HitboxBehavior, HitboxId};
            use crate::{geometry::*, Case, Shape};
            use gpui_util::collections::FxHashMap;
slotmap::new_key_type! {
    /// Stable identity for a surface in a window composition tree.
    pub struct CompositionSurfaceId;
}
#[derive(Default)]
pub(crate) struct SurfaceInput {
    order: Vec<(CompositionSurfaceId, Option<Bounds<Pixels>>)>,
    scope: Option<CompositionSurfaceId>,
    base: Option<CompositionSurfaceId>,
    owners: FxHashMap<HitboxId, CompositionSurfaceId>,
    hitboxes: FxHashMap<CompositionSurfaceId, Vec<Hitbox>>,
}

impl SurfaceInput {
    pub(crate) fn clear(&mut self) {
        self.scope = None;
        self.base = None;
        self.order.clear();
        self.owners.clear();
        for hitboxes in self.hitboxes.values_mut() {
            hitboxes.clear();
        }
    }
}
pub(crate) fn hit_test(
    frame: &crate::before::window::Frame,
    point: Point<Pixels>,
) -> Option<crate::before::window::HitTest> {
    let input = &frame.fast_composition_input;
    if input.order.is_empty() {
        return None;
    }
    let mut result = crate::before::window::HitTest::default();
    let mut hover = None;
    'surfaces: for (surface, native) in input.order.iter().rev() {
        if let Some(bounds) = native {
            if bounds.contains(&point) {
                break;
            }
            continue;
        }
        let Some(hitboxes) = input.hitboxes.get(surface) else {
            continue;
        };
        for hitbox in hitboxes.iter().rev() {
            if hitbox.bounds.contains(&point) {
                result.ids.push(hitbox.id);
                if hover.is_none() && hitbox.behavior == HitboxBehavior::BlockMouseExceptScroll {
                    hover = Some(result.ids.len());
                }
                if hitbox.behavior == HitboxBehavior::BlockMouse {
                    break 'surfaces;
                }
            }
        }
    }
    result.hover_hitbox_count = hover.unwrap_or(result.ids.len());
    Some(result)
}

            // Fixture-only construct an actual SurfaceInput order and map
            // for a small clipped visible base plus a native overlay.
            pub(crate) fn fixture(case: &Case, raw: &[Hitbox]) -> SurfaceInput {
                let mut input = SurfaceInput::default();
                if case.shape == Shape::Native {
                    let mut ids = slotmap::SlotMap::<CompositionSurfaceId, ()>::with_key();
                    let base = ids.insert(());
                    let native = ids.insert(());
                    input.base = Some(base);
                    input.order.push((base, None));
                    input.order.push((native, Some(rect(0., 0., 100., 10.))));
                    // Only fully clipped visible rows; no fake row geometry.
                    input.hitboxes.insert(base, raw.iter().take(19).cloned().collect());
                }
                input
            }
        }
        pub(crate) mod pointer {
            use super::super::window::{Frame, HitTest, Window};
pub(crate) fn hit_test(window: &Window, frame: &Frame) -> HitTest {
    if window.fast_pointer_outside {
        HitTest::default()
    } else {
        frame.hit_test(window.mouse_position)
    }
}

        }
    }

    pub(super) use window::{layout, parity, sample};
}

mod after {
    use super::*;
    pub(crate) mod window {
        use super::*;
        use smallvec::SmallVec;
        use derive_more::Deref;
        use std::fmt::Debug;
#[derive(Default, Eq, PartialEq)]
pub(crate) struct HitTest {
    pub(crate) ids: SmallVec<[HitboxId; 8]>,
    pub(crate) hover_hitbox_count: usize,
}
#[derive(Copy, Clone, Debug, Eq, PartialEq, Hash)]
pub struct HitboxId(u64);
/// Tests the clipped vertical axis first, so a point off the row doesn't
/// need the horizontal intersection. Keep the same rounded, half-open
/// extent as `intersect(...).contains(...)` at fractional clip edges.
#[inline]
fn hitbox_contains(
    bounds: &Bounds<Pixels>,
    mask: &Bounds<Pixels>,
    position: Point<Pixels>,
) -> bool {
    let contains_axis = |at, a, a_size, b, b_size| {
        let start = if a > b { a } else { b };
        if at < start {
            return false;
        }
        let a_end = a + a_size;
        let b_end = b + b_size;
        let end = if a_end < b_end { a_end } else { b_end };
        let end = if end > start { end } else { start };
        at < start + (end - start)
    };

    contains_axis(
        position.y,
        bounds.origin.y,
        bounds.size.height,
        mask.origin.y,
        mask.size.height,
    ) && contains_axis(
        position.x,
        bounds.origin.x,
        bounds.size.width,
        mask.origin.x,
        mask.size.width,
    )
}

const MIN_DISPATCH_HITBOX_VISITS: usize = 256;

/// Hit testing without native composition, separate from native surface ordering.
#[inline(always)]
fn hit_test_flat(hitboxes: &[Hitbox], position: Point<Pixels>) -> HitTest {
    hit_test_flat_with(hitboxes, position, |hit_test, _| hit_test)
}

/// The ordinary caller ignores the visited count. Dispatch may certify that
/// the actual traversal, not just the total number of hitboxes, was expensive.
#[inline(never)]
fn hit_test_flat_with<R>(
    hitboxes: &[Hitbox],
    position: Point<Pixels>,
    complete: impl FnOnce(HitTest, usize) -> R,
) -> R {
    let mut set_hover_hitbox_count = false;
    let mut hit_test = HitTest::default();
    let mut remaining = hitboxes.iter().rev();
    for hitbox in remaining.by_ref() {
        if hitbox_contains(&hitbox.bounds, &hitbox.content_mask.bounds, position) {
            hit_test.ids.push(hitbox.id);
            if !set_hover_hitbox_count && hitbox.behavior == HitboxBehavior::BlockMouseExceptScroll
            {
                hit_test.hover_hitbox_count = hit_test.ids.len();
                set_hover_hitbox_count = true;
            }
            if hitbox.behavior == HitboxBehavior::BlockMouse {
                break;
            }
        }
    }
    if !set_hover_hitbox_count {
        hit_test.hover_hitbox_count = hit_test.ids.len();
    }
    complete(hit_test, hitboxes.len() - remaining.len())
}

#[derive(Clone, Debug, Deref)]
pub struct Hitbox {
    /// A unique identifier for the hitbox.
    pub id: HitboxId,
    /// The bounds of the hitbox.
    #[deref]
    pub bounds: Bounds<Pixels>,
    /// The content mask when the hitbox was inserted.
    pub content_mask: ContentMask<Pixels>,
    /// Flags that specify hitbox behavior.
    pub behavior: HitboxBehavior,
}
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
pub enum HitboxBehavior {
    /// Normal hitbox mouse behavior, doesn't affect mouse handling for other hitboxes.
    #[default]
    Normal,

    /// All hitboxes behind this hitbox will be ignored and so will have `hitbox.is_hovered() ==
    /// false` and `hitbox.should_handle_scroll() == false`. Typically for elements this causes
    /// skipping of all mouse events, hover styles, and tooltips. This flag is set by
    /// [`InteractiveElement::occlude`].
    ///
    /// For mouse handlers that check those hitboxes, this behaves the same as registering a
    /// bubble-phase handler for every mouse event type:
    ///
    /// ```ignore
    /// window.on_mouse_event(move |_: &EveryMouseEventTypeHere, phase, window, cx| {
    ///     if phase == DispatchPhase::Capture && hitbox.is_hovered(window) {
    ///         cx.stop_propagation();
    ///     }
    /// })
    /// ```
    ///
    /// This has effects beyond event handling - any use of hitbox checking, such as hover
    /// styles and tooltips. These other behaviors are the main point of this mechanism. An
    /// alternative might be to not affect mouse event handling - but this would allow
    /// inconsistent UI where clicks and moves interact with elements that are not considered to
    /// be hovered.
    BlockMouse,

    /// All hitboxes behind this hitbox will have `hitbox.is_hovered() == false`, even when
    /// `hitbox.should_handle_scroll() == true`. Typically for elements this causes all mouse
    /// interaction except scroll events to be ignored - see the documentation of
    /// [`Hitbox::is_hovered`] for details. This flag is set by
    /// [`InteractiveElement::block_mouse_except_scroll`].
    ///
    /// For mouse handlers that check those hitboxes, this behaves the same as registering a
    /// bubble-phase handler for every mouse event type **except** `ScrollEvent`:
    ///
    /// ```ignore
    /// window.on_mouse_event(move |_: &EveryMouseEventTypeExceptScroll, phase, window, cx| {
    ///     if phase == DispatchPhase::Bubble && hitbox.should_handle_scroll(window) {
    ///         cx.stop_propagation();
    ///     }
    /// })
    /// ```
    ///
    /// See the documentation of [`Hitbox::is_hovered`] for details of why `ScrollEvent` is
    /// handled differently than other mouse events. If also blocking these scroll events is
    /// desired, then a `cx.stop_propagation()` handler like the one above can be used.
    ///
    /// This has effects beyond event handling - this affects any use of `is_hovered`, such as
    /// hover styles and tooltips. These other behaviors are the main point of this mechanism.
    /// An alternative might be to not affect mouse event handling - but this would allow
    /// inconsistent UI where clicks and moves interact with elements that are not considered to
    /// be hovered.
    BlockMouseExceptScroll,
}
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
#[repr(C)]
pub struct ContentMask<P: Clone + Debug + Default + PartialEq> {
    /// The bounds
    pub bounds: Bounds<P>,
}


        impl HitTest {
            // Fixture observation only: no clone in timed path.
            fn snapshot(&self) -> Snapshot {
                Snapshot {
                    ids: self.ids.iter().map(|id| id.0).collect(),
                    hover_hitbox_count: self.hover_hitbox_count,
                }
            }
        }

        pub(crate) struct Frame {
            hitboxes: Vec<Hitbox>,
            pub(crate) fast_composition_input: super::fast::composition::SurfaceInput,
        }

        impl Frame {
    pub(crate) fn hit_test(&self, position: Point<Pixels>) -> HitTest {
        if let Some(hit_test) = crate::after::fast::composition::hit_test(self, position) {
            return hit_test;
        }
        if self.hitboxes.is_empty() {
            return HitTest::default();
        }
        hit_test_flat(&self.hitboxes, position)
    }

            fn fixture(case: &Case, shifted: bool) -> Self {
                let hitboxes: Vec<_> = (0..case.rows).map(|i| {
                    let (bounds, mask, behavior) = row(case, i, shifted);
                    Hitbox {
                        id: HitboxId(i as u64 + 1),
                        bounds,
                        content_mask: ContentMask { bounds: mask },
                        behavior: match behavior {
                            0 => HitboxBehavior::Normal,
                            1 => HitboxBehavior::BlockMouse,
                            2 => HitboxBehavior::BlockMouseExceptScroll,
                            _ => unreachable!(),
                        },
                    }
                }).collect();
                let fast_composition_input =
                    super::fast::composition::fixture(case, &hitboxes);
                Self { hitboxes, fast_composition_input }
            }
        }

        pub(crate) struct Window {
            rendered_frame: Frame,
            pub(crate) mouse_position: Point<Pixels>,
            mouse_hit_test: HitTest,
        fast_dispatch_hit_test: Option<[u32; 2]>,
            pub(crate) fast_pointer_outside: bool,
        }

        impl Window {
    pub(crate) fn invalidate_dispatch_hit_test(&mut self) {
        self.fast_dispatch_hit_test = None;
    }

    fn update_dispatch_hit_test(&mut self) {
        // Outside the window, pointer::hit_test returns the empty result.
        if self.fast_pointer_outside {
            if self.fast_dispatch_hit_test.is_some() {
                self.invalidate_dispatch_hit_test();
            }
            self.mouse_hit_test = HitTest::default();
            return;
        }

        // Keep the original Frame::hit_test branch order. Native composition
        // and empty/small raw input do not inspect or create a certificate.
        let position = self.mouse_position;
        if let Some(hit_test) = crate::after::fast::composition::hit_test(&self.rendered_frame, position) {
            self.mouse_hit_test = hit_test;
            return;
        }
        let hitboxes = &self.rendered_frame.hitboxes;
        if hitboxes.is_empty() {
            self.mouse_hit_test = HitTest::default();
        } else if hitboxes.len() < MIN_DISPATCH_HITBOX_VISITS {
            self.mouse_hit_test = hit_test_flat(hitboxes, position);
        } else {
            self.update_large_flat_dispatch_hit_test(position);
        }
    }

    // A certificate can only describe this finalized, large flat frame.
    // Keep the witness/tuple/finite-coordinate work off ordinary dispatch.
    #[inline(never)]
    fn update_large_flat_dispatch_hit_test(&mut self, position: Point<Pixels>) {
        if let Some(point) = self.fast_dispatch_hit_test {
            if point == [position.x.0.to_bits(), position.y.0.to_bits()] {
                return;
            }
            self.invalidate_dispatch_hit_test();
        }
        let (hit_test, expensive) =
            hit_test_flat_with(&self.rendered_frame.hitboxes, position, |hit_test, visited| {
                (hit_test, visited >= MIN_DISPATCH_HITBOX_VISITS)
            });
        self.mouse_hit_test = hit_test;
        if expensive && position.x.0.is_finite() && position.y.0.is_finite() {
            self.fast_dispatch_hit_test = Some([position.x.0.to_bits(), position.y.0.to_bits()]);
        }
    }

    fn update_for_fixture(&mut self) { self.update_dispatch_hit_test(); }

            fn fixture(case: &Case) -> Self {
                Self {
                    rendered_frame: Frame::fixture(case, false),
                    mouse_position: point(0., 0.),
                    mouse_hit_test: HitTest::default(),
                    fast_dispatch_hit_test: None,
                    fast_pointer_outside: false,
                }
            }
            fn step(&mut self, step: Step, next: &mut Frame) {
                if step.replace_frame {
                    std::mem::swap(&mut self.rendered_frame, next);
                    self.invalidate_dispatch_hit_test();
                }
                self.mouse_position = step.position;
                self.fast_pointer_outside = step.outside;
                self.update_for_fixture();
            }
        }

        pub(crate) fn parity(case: &Case) -> Vec<Snapshot> {
            let mut window = Window::fixture(case);
            let mut next = Frame::fixture(case, true);
            let mut snapshots = Vec::new();
            for _ in 0..4 {
                for step in steps(case.pattern) {
                    let point = step.position;
                    let same_proof = !step.replace_frame && !step.outside
                        && point.x.0.is_finite() && point.y.0.is_finite()
                        && window.fast_dispatch_hit_test
                            == Some([point.x.0.to_bits(), point.y.0.to_bits()]);
                    let allocation = window.mouse_hit_test.ids.spilled()
                        .then(|| window.mouse_hit_test.ids.as_ptr());
                    window.step(step, &mut next);
                    if same_proof {
                        if let Some(allocation) = allocation {
                            assert_eq!(window.mouse_hit_test.ids.as_ptr(), allocation);
                        }
                    }
                    let expected = super::fast::pointer::hit_test(&window, &window.rendered_frame);
                    assert!(window.mouse_hit_test == expected);
                    let visited = if step.outside || case.shape == Shape::Native {
                        0
                    } else {
                        let rows = &window.rendered_frame.hitboxes;
                        rows.iter().rev()
                            .position(|row| row.behavior == HitboxBehavior::BlockMouse
                                && hitbox_contains(&row.bounds, &row.content_mask.bounds, point))
                            .map_or(rows.len(), |index| index + 1)
                    };
                    let exact_depth = match case.shape {
                        Shape::TopBlock => Some(1),
                        Shape::Depth255 => Some(255),
                        Shape::Depth256 => Some(256),
                        Shape::Depth257 => Some(257),
                        Shape::PartialTop if point.y.0 == 2. => Some(1),
                        Shape::PartialTop => Some(case.rows),
                        _ => None,
                    };
                    if !step.outside {
                        if let Some(expected) = exact_depth {
                            assert_eq!(visited, expected, "{} visit depth", case.name);
                        }
                    }
                    let expected_certificate = if visited >= MIN_DISPATCH_HITBOX_VISITS
                        && point.x.0.is_finite() && point.y.0.is_finite()
                    {
                        Some([point.x.0.to_bits(), point.y.0.to_bits()])
                    } else {
                        None
                    };
                    assert_eq!(window.fast_dispatch_hit_test, expected_certificate, "{} proof", case.name);
                    snapshots.push(window.mouse_hit_test.snapshot());
                }
            }
            snapshots
        }

        pub(crate) fn sample(case: &Case) -> (f64, f64) {
            let mut window = Window::fixture(case);
            let mut next = Frame::fixture(case, true);
            let steps = steps(case.pattern);
            let c = cpu_ns();
            let w = Instant::now();
            for _ in 0..case.repeats {
                for &step in black_box(&steps) {
                    window.step(step, &mut next);
                    black_box(window.mouse_hit_test.ids.as_slice());
                    black_box(window.mouse_hit_test.hover_hitbox_count);
                }
            }
            let wall = w.elapsed().as_nanos();
            let cpu = cpu_ns() - c;
            let n = (case.repeats * steps.len()) as f64;
            (cpu as f64 / n, wall as f64 / n)
        }

        pub(crate) fn layout() -> [usize; 6] {
            [
                std::mem::size_of::<Pixels>(),
                std::mem::size_of::<Point<Pixels>>(),
                std::mem::size_of::<Bounds<Pixels>>(),
                std::mem::size_of::<Hitbox>(),
                std::mem::size_of::<HitTest>(),
                std::mem::size_of::<Window>(),
            ]
        }
    }

    pub(crate) mod fast {
        pub(crate) mod composition {
            use super::super::window::{Hitbox, HitboxBehavior, HitboxId};
            use crate::{geometry::*, Case, Shape};
            use gpui_util::collections::FxHashMap;
slotmap::new_key_type! {
    /// Stable identity for a surface in a window composition tree.
    pub struct CompositionSurfaceId;
}
#[derive(Default)]
pub(crate) struct SurfaceInput {
    order: Vec<(CompositionSurfaceId, Option<Bounds<Pixels>>)>,
    scope: Option<CompositionSurfaceId>,
    base: Option<CompositionSurfaceId>,
    owners: FxHashMap<HitboxId, CompositionSurfaceId>,
    hitboxes: FxHashMap<CompositionSurfaceId, Vec<Hitbox>>,
}

impl SurfaceInput {
    pub(crate) fn clear(&mut self) {
        self.scope = None;
        self.base = None;
        self.order.clear();
        self.owners.clear();
        for hitboxes in self.hitboxes.values_mut() {
            hitboxes.clear();
        }
    }
}
pub(crate) fn hit_test(
    frame: &crate::after::window::Frame,
    point: Point<Pixels>,
) -> Option<crate::after::window::HitTest> {
    let input = &frame.fast_composition_input;
    if input.order.is_empty() {
        return None;
    }
    let mut result = crate::after::window::HitTest::default();
    let mut hover = None;
    'surfaces: for (surface, native) in input.order.iter().rev() {
        if let Some(bounds) = native {
            if bounds.contains(&point) {
                break;
            }
            continue;
        }
        let Some(hitboxes) = input.hitboxes.get(surface) else {
            continue;
        };
        for hitbox in hitboxes.iter().rev() {
            if hitbox.bounds.contains(&point) {
                result.ids.push(hitbox.id);
                if hover.is_none() && hitbox.behavior == HitboxBehavior::BlockMouseExceptScroll {
                    hover = Some(result.ids.len());
                }
                if hitbox.behavior == HitboxBehavior::BlockMouse {
                    break 'surfaces;
                }
            }
        }
    }
    result.hover_hitbox_count = hover.unwrap_or(result.ids.len());
    Some(result)
}

            // Fixture-only construct an actual SurfaceInput order and map
            // for a small clipped visible base plus a native overlay.
            pub(crate) fn fixture(case: &Case, raw: &[Hitbox]) -> SurfaceInput {
                let mut input = SurfaceInput::default();
                if case.shape == Shape::Native {
                    let mut ids = slotmap::SlotMap::<CompositionSurfaceId, ()>::with_key();
                    let base = ids.insert(());
                    let native = ids.insert(());
                    input.base = Some(base);
                    input.order.push((base, None));
                    input.order.push((native, Some(rect(0., 0., 100., 10.))));
                    // Only fully clipped visible rows; no fake row geometry.
                    input.hitboxes.insert(base, raw.iter().take(19).cloned().collect());
                }
                input
            }
        }
        pub(crate) mod pointer {
            use super::super::window::{Frame, HitTest, Window};
pub(crate) fn hit_test(window: &Window, frame: &Frame) -> HitTest {
    if window.fast_pointer_outside {
        HitTest::default()
    } else {
        frame.hit_test(window.mouse_position)
    }
}

        }
    }

    pub(super) use window::{layout, parity, sample};
}

fn cases() -> Vec<Case> {
    use Shape::*;
    use Pattern::*;
    let make = |name, rows, shape, pattern, repeats| Case { name, rows, shape, pattern, repeats };
    vec![
        make("ordinary-empty", 0, Sparse, Warm, 50_000),
        make("ordinary-one-moved", 1, Sparse, Moved, 50_000),
        make("ordinary-eight-burst", 8, Sparse, Burst, 40_000),
        make("ordinary32-warm", 32, Sparse, Warm, 25_000),
        make("ordinary32-moved", 32, Sparse, Moved, 25_000),
        make("threshold255-burst", 255, Sparse, Burst, 4_000),
        make("threshold256-burst", 256, Sparse, Burst, 4_000),
        make("threshold256-moved", 256, Sparse, Moved, 4_000),
        make("catalog1024-burst", 1024, Sparse, Burst, 1_500),
        make("catalog8193-burst", 8193, Sparse, Burst, 160),
        make("catalog8193-warm", 8193, Sparse, Warm, 160),
        make("catalog8193-moved", 8193, Sparse, Moved, 160),
        make("catalog8193-frame-churn", 8193, Sparse, Churn, 160),
        make("catalog8193-mixed", 8193, Sparse, Mixed, 160),
        make("clip8193-burst", 8193, ClipMiss, Burst, 160),
        make("top-block1024-warm", 1024, TopBlock, Warm, 30_000),
        make("top-block1024-moved", 1024, TopBlock, Moved, 30_000),
        make("top-block8193-warm", 8193, TopBlock, Warm, 30_000),
        make("top-block8193-moved", 8193, TopBlock, Moved, 30_000),
        make("scroll-block256-burst", 256, ScrollBlock, Burst, 4_000),
        make("spill1024-warm", 1024, Spill, Warm, 500),
        make("spill1024-moved", 1024, Spill, Moved, 500),
        make("outside256", 256, Sparse, Outside, 40_000),
        make("exit-reentry1024", 1024, Sparse, Exit, 1_500),
        make("nonfinite1024", 1024, Sparse, NonFinite, 1_500),
        make("native256-warm", 256, Native, Warm, 30_000),
        make("native1024-moved", 1024, Native, Moved, 20_000),
        make("fractional32-edge", 32, Fractional, FractionalEdge, 25_000),
        make("fractional1024-edge", 1024, Fractional, FractionalEdge, 1_500),
        make("depth255-8193-warm", 8193, Depth255, Warm, 1_500),
        make("depth255-8193-moved", 8193, Depth255, Moved, 1_500),
        make("depth256-8193-warm", 8193, Depth256, Warm, 1_500),
        make("depth256-8193-moved", 8193, Depth256, Moved, 1_500),
        make("depth257-8193-burst", 8193, Depth257, Burst, 1_500),
        make("partial-top8193-mixed", 8193, PartialTop, Mixed, 160),
        make("native8193-burst", 8193, Native, Burst, 30_000),
        make("outside0", 0, Sparse, Outside, 40_000),
        make("outside8193", 8193, Sparse, Outside, 40_000),
        make("ordinary-empty-moved", 0, Sparse, Moved, 50_000),
        make("ordinary-empty-churn", 0, Sparse, Churn, 50_000),
        make("native0-warm", 0, Native, Warm, 30_000),
        make("native1-moved", 1, Native, Moved, 30_000),
        make("native256-miss-warm", 256, Native, NativeMissWarm, 30_000),
    ]
}

fn parity(case: &Case) {
    let a = before::parity(case);
    let b = after::parity(case);
    assert_eq!(a, b, "{}", case.name);
    if case.shape == Shape::Fractional {
        let expected = [Some(1u64), None, None, Some(1), None, Some(1), None, None, Some(2)];
        for (i, snapshot) in a.iter().enumerate() {
            let id = expected[(i % 18) / 2];
            assert_eq!(snapshot.ids.as_slice(), id.as_slice(), "{} fractional step {}", case.name, i);
            assert_eq!(snapshot.hover_hitbox_count, usize::from(id.is_some()));
        }
    }
    if matches!(case.pattern, Pattern::NativeMissWarm) {
        for snapshot in &a {
            assert_eq!(snapshot.ids.as_slice(), &[2], "{} visible base hit", case.name);
            assert_eq!(snapshot.hover_hitbox_count, 1);
        }
    } else if case.shape == Shape::Native && case.rows <= 1 {
        assert!(a.iter().all(|snapshot| snapshot.ids.is_empty() && snapshot.hover_hitbox_count == 0));
    }
    let ids = a.iter().map(|s| s.ids.len()).sum::<usize>();
    let hover = a.iter().map(|s| s.hover_hitbox_count).sum::<usize>();
    println!("parity {} rows={} steps={} ids={} hover={}", case.name, case.rows, a.len(), ids, hover);
}

fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next().expect("parity | time");
    let selected = args.next().unwrap_or_else(|| "all".to_owned());
    let a_layout = before::layout();
    let b_layout = after::layout();
    assert_eq!(&a_layout[..5], &b_layout[..5]);
    assert_eq!(&a_layout[..3], &[4, 8, 16]);
    println!("layout phase-only Pixel Point Bounds Hitbox HitTest WindowShell A={:?} B={:?}",
        a_layout, b_layout);
    let cases = cases();
    assert!(selected == "all" || cases.iter().any(|c| c.name == selected));
    for case in cases.iter().filter(|c| selected == "all" || c.name == selected) {
        parity(case);
        if mode == "time" {
            let _ = before::sample(case);
            let _ = after::sample(case);
            for pair in 0..9 {
                let order = match pair % 3 {
                    0 => ["A0", "B", "A1"],
                    1 => ["B", "A1", "A0"],
                    _ => ["A1", "A0", "B"],
                };
                for arm in order {
                    let (cpu, wall) = if arm == "B" {
                        after::sample(case)
                    } else {
                        before::sample(case)
                    };
                    println!("time {} pair={} arm={} events={} cpu_ns={:.6} wall_ns={:.6}",
                        case.name, pair, arm, case.repeats * 18, cpu, wall);
                }
            }
        } else {
            assert_eq!(mode, "parity");
        }
    }
}
