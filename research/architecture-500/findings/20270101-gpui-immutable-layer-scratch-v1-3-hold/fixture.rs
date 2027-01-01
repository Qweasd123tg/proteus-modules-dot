//! Source-linked immutable LayerContent sort-workspace lifetime fixture.
//! Reduced Scene host, real scalar/primitive layouts; no actual Window/GPU.
//! PathTiles payload is an opaque fixture owner, not raster geometry.
//! Exact draw-order sorter and exact old/new LayerContent conversions.
//! No full-frame rendering, layer promotion, clip compilation or app PSS claim.
#![allow(dead_code, unused_imports, private_interfaces, unfulfilled_lint_expectations)]
use std::{collections::VecDeque, fmt::{self,Debug,Formatter}, rc::Rc, ops::Range, hash::{Hash,Hasher}, hint::black_box, time::Instant};

pub type DrawOrder = u32;

/// A boolean stored as a `u32` so that GPU-facing structs contain no
/// compiler-inserted padding bytes, which would be undefined behavior to
/// reinterpret as `&[u8]` when writing instance buffers. Guaranteed to be
/// `0` or `1` by construction; shaders read it as a `u32`/`uint`.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
#[repr(transparent)]
pub struct PaddedBool32(u32);

impl From<bool> for PaddedBool32 {
    fn from(value: bool) -> Self {
        PaddedBool32(value as u32)
    }
}

impl PaddedBool32 {
    /// The wrapped boolean.
    pub fn as_bool(self) -> bool {
        self.0 != 0
    }
}
#[derive(Clone, Copy, Default, PartialEq)]
#[repr(transparent)]
pub struct ScaledPixels(pub f32);
impl Eq for ScaledPixels {}

impl PartialOrd for ScaledPixels {
    fn partial_cmp(&self, other: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(other))
    }
}

// `BoundsTree` encodes this ordering as integers in `total_order_bits`, so
// changing it must change that too.
impl Ord for ScaledPixels {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        self.0.total_cmp(&other.0)
    }
}

impl Debug for ScaledPixels {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}px (scaled)", self.0)
    }
}
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
#[repr(transparent)]
pub struct DevicePixels(pub i32);
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Point<T: Clone + Debug + Default + PartialEq> {
    /// The x coordinate of the point.
    pub x: T,
    /// The y coordinate of the point.
    pub y: T,
}
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Size<T: Clone + Debug + Default + PartialEq> {
    /// The width component of the size.
    pub width: T,
    /// The height component of the size.
    pub height: T,
}
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Bounds<T: Clone + Debug + Default + PartialEq> {
    /// The origin point of this area.
    pub origin: Point<T>,
    /// The size of the rectangle.
    pub size: Size<T>,
}
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Edges<T: Clone + Debug + Default + PartialEq> {
    /// The size of the top edge.
    pub top: T,
    /// The size of the right edge.
    pub right: T,
    /// The size of the bottom edge.
    pub bottom: T,
    /// The size of the left edge.
    pub left: T,
}
#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
#[repr(C)]
pub struct Corners<T: Clone + Debug + Default + PartialEq> {
    /// The value associated with the top left corner.
    pub top_left: T,
    /// The value associated with the top right corner.
    pub top_right: T,
    /// The value associated with the bottom right corner.
    pub bottom_right: T,
    /// The value associated with the bottom left corner.
    pub bottom_left: T,
}
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq)]
#[repr(C)]
pub struct ContentMask<P: Clone + Debug + Default + PartialEq> {
    /// The bounds
    pub bounds: Bounds<P>,
}
#[derive(Default, Copy, Clone, Debug, PartialEq)]
#[repr(C)]
pub struct Hsla {
    /// Hue, in a range from 0 to 1
    pub h: f32,

    /// Saturation, in a range from 0 to 1
    pub s: f32,

    /// Lightness, in a range from 0 to 1
    pub l: f32,

    /// Alpha, in a range from 0 to 1
    pub a: f32,
}
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(C)]
pub(crate) enum BackgroundTag {
    Solid = 0,
    LinearGradient = 1,
    PatternSlash = 2,
    Checkerboard = 3,
}
#[derive(Debug, Clone, Copy, PartialEq, Default)]
#[repr(C)]
pub enum ColorSpace {
    #[default]
    /// The sRGB color space.
    Srgb = 0,
    /// The Oklab color space.
    Oklab = 1,
}
#[derive(Debug, Clone, Copy, Default, PartialEq)]
#[repr(C)]
pub struct LinearColorStop {
    /// The color of the color stop.
    pub color: Hsla,
    /// The percentage of the gradient, in the range 0.0 to 1.0.
    pub percentage: f32,
}
#[derive(Clone, Copy, PartialEq)]
#[repr(C)]
pub struct Background {
    pub(crate) tag: BackgroundTag,
    pub(crate) color_space: ColorSpace,
    pub(crate) solid: Hsla,
    pub(crate) gradient_angle_or_pattern_height: f32,
    pub(crate) colors: [LinearColorStop; 2],
    /// Padding for alignment for repr(C) layout.
    pad: u32,
}
impl std::fmt::Debug for Background {
    fn fmt(&self, f: &mut Formatter<'_>) -> fmt::Result {
        match self.tag {
            BackgroundTag::Solid => write!(f, "Solid({:?})", self.solid),
            BackgroundTag::LinearGradient => write!(
                f,
                "LinearGradient({}, {:?}, {:?})",
                self.gradient_angle_or_pattern_height, self.colors[0], self.colors[1]
            ),
            BackgroundTag::PatternSlash => write!(
                f,
                "PatternSlash({:?}, {})",
                self.solid, self.gradient_angle_or_pattern_height
            ),
            BackgroundTag::Checkerboard => write!(
                f,
                "Checkerboard({:?}, {})",
                self.solid, self.gradient_angle_or_pattern_height
            ),
        }
    }
}
impl Default for Background {
    fn default() -> Self {
        Self {
            tag: BackgroundTag::Solid,
            solid: Hsla::default(),
            color_space: ColorSpace::default(),
            gradient_angle_or_pattern_height: 0.0,
            colors: [LinearColorStop::default(), LinearColorStop::default()],
            pad: 0,
        }
    }
}
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
#[repr(C)]
#[expect(missing_docs)]
pub struct AtlasTile {
    /// The texture this tile belongs to.
    pub texture_id: AtlasTextureId,
    /// The unique ID of this tile within its texture.
    pub tile_id: TileId,
    /// Padding around the tile content in pixels.
    pub padding: u32,
    /// The bounds of this tile within the texture.
    pub bounds: Bounds<DevicePixels>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[repr(C)]
#[expect(missing_docs)]
pub struct AtlasTextureId {
    // We use u32 instead of usize for Metal Shader Language compatibility
    /// The index of this texture in the atlas.
    pub index: u32,
    /// The kind of content stored in this texture.
    pub kind: AtlasTextureKind,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[repr(C)]
#[cfg_attr(
    all(
        any(target_os = "linux", target_os = "freebsd"),
        not(any(feature = "x11", feature = "wayland"))
    ),
    allow(dead_code)
)]
#[expect(missing_docs)]
pub enum AtlasTextureKind {
    Monochrome = 0,
    Polychrome = 1,
    Subpixel = 2,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
#[repr(C)]
#[expect(missing_docs)]
pub struct TileId(pub u32);
#[derive(Default, Debug, Copy, Clone)]
#[repr(C)]
#[expect(missing_docs)]
pub struct Quad {
    pub order: DrawOrder,
    pub border_style: BorderStyle,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub background: Background,
    pub border_color: Hsla,
    pub corner_radii: Corners<ScaledPixels>,
    pub border_widths: Edges<ScaledPixels>,
}

#[derive(Debug, Copy, Clone)]
#[repr(C)]
#[expect(missing_docs)]
pub struct Underline {
    pub order: DrawOrder,
    /// The requested thickness in device pixels, before `thickness` is rounded to whole device
    /// pixels. A wavy underline's period and amplitude scale with it, so the wave keeps its
    /// logical size at every scale factor.
    pub wave_thickness: ScaledPixels,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub color: Hsla,
    pub thickness: ScaledPixels,
    pub wavy: PaddedBool32,
}
#[derive(Debug, Copy, Clone)]
#[repr(C)]
#[expect(missing_docs)]
pub struct Shadow {
    pub order: DrawOrder,
    pub blur_radius: ScaledPixels,
    pub bounds: Bounds<ScaledPixels>,
    pub corner_radii: Corners<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub color: Hsla,
    pub shape_bounds: Bounds<ScaledPixels>,
    pub shape_corner_radii: Corners<ScaledPixels>,
    pub inset: PaddedBool32,
    pub pad: u32, // align to 8 bytes
}
#[derive(Default, Debug, Clone, Copy, PartialEq, Eq, Hash)]
#[repr(C)]
pub enum BorderStyle {
    /// A solid border.
    #[default]
    Solid = 0,
    /// A dashed border.
    Dashed = 1,
}
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(C)]
pub struct TransformationMatrix {
    /// 2x2 matrix containing rotation and scale,
    /// stored row-major
    pub rotation_scale: [[f32; 2]; 2],
    /// translation vector
    pub translation: [f32; 2],
}

impl Eq for TransformationMatrix {}
impl TransformationMatrix {    pub fn unit() -> Self {
        Self {
            rotation_scale: [[1.0, 0.0], [0.0, 1.0]],
            translation: [0.0, 0.0],
        }
    }

}
#[derive(Copy, Clone, Debug)]
#[repr(C)]
#[expect(missing_docs)]
pub struct MonochromeSprite {
    pub order: DrawOrder,
    pub animation: SpriteAnimationId,
    pub tile: AtlasTile,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub color: Hsla,
    pub transformation: TransformationMatrix,
}

/// Refers to an animation of the scene a sprite is inserted into.
///
/// A single `u32` so it fits the sprite's existing padding and leaves the
/// instance layout unchanged on every backend; renderers ignore it.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
#[repr(transparent)]
pub struct SpriteAnimationId(u32);

impl SpriteAnimationId {
    /// No animation.
    pub const NONE: Self = Self(u32::MAX);
}

impl Default for SpriteAnimationId {
    fn default() -> Self {
        Self::NONE
    }
}
#[derive(Copy, Clone, Debug)]
#[repr(C)]
#[expect(missing_docs)]
pub struct SubpixelSprite {
    pub order: DrawOrder,
    pub pad: u32, // align to 8 bytes
    pub tile: AtlasTile,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub color: Hsla,
    pub transformation: TransformationMatrix,
}
#[derive(Copy, Clone, Debug)]
#[repr(C)]
#[expect(missing_docs)]
pub struct PolychromeSprite {
    pub order: DrawOrder,
    pub pad: u32,
    pub tile: AtlasTile,
    pub grayscale: PaddedBool32,
    pub opacity: f32,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub corner_radii: Corners<ScaledPixels>,
}
#[derive(Clone, Debug)]
#[allow(missing_docs)]
pub struct PaintSurface {
    pub order: DrawOrder,
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    #[cfg(any(target_os = "macos", target_os = "ios"))]
    pub image_buffer: objc2_core_foundation::CFRetained<objc2_core_video::CVPixelBuffer>,
}
#[derive(Copy, Clone, Debug, Eq, PartialEq, Hash)]
pub struct HitboxId(u64);
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash)]
pub struct NativeViewId(u64);
#[derive(Clone, Copy, Debug)]
pub struct PaintNativeView {
    /// The view's position among the scene's other primitives.
    pub order: DrawOrder,
    /// The view these bounds belong to.
    pub id: NativeViewId,
    /// The hitbox that decides whether a mouse position reaches the view.
    pub hitbox_id: HitboxId,
    /// Where the view is laid out, before clipping.
    pub bounds: Bounds<ScaledPixels>,
    /// The clip applied to the view.
    pub content_mask: ContentMask<ScaledPixels>,
    /// The color to show where the view has not caught up with these bounds,
    /// or a transparent color for none.
    pub background: Hsla,
}
#[derive(Clone, Copy, Debug)]
#[repr(C)]
#[expect(missing_docs)]
pub struct PathPaint {
    /// The path's bounds, in device pixels.
    pub bounds: Bounds<ScaledPixels>,
    pub content_mask: ContentMask<ScaledPixels>,
    pub color: Background,
    pub even_odd: PaddedBool32,
    pub pad: u32, // align to 8 bytes
}
#[derive(Clone, Debug)]
#[expect(missing_docs)]
pub struct PaintedPath {
    pub(crate) order: DrawOrder,
    pub(crate) bounds: Bounds<ScaledPixels>,
    pub(crate) tiles: Rc<PathTiles>,
    pub(crate) paint: PathPaint,
}
#[derive(Debug, Default)]
pub struct PathTiles { payload: Vec<u8> }
pub(crate) enum PaintOperation {
    Primitive(Primitive),
    StartLayer(Bounds<ScaledPixels>),
    EndLayer,
    FastRoundedClip(crate::fast::rounded_clip::ClipOperation),
}

#[derive(Clone)]
#[expect(missing_docs)]
pub enum Primitive {
    Shadow(Shadow),
    Quad(Quad),
    Path(PaintedPath),
    Underline(Underline),
    MonochromeSprite(MonochromeSprite),
    SubpixelSprite(SubpixelSprite),
    PolychromeSprite(PolychromeSprite),
    Surface(PaintSurface),
    NativeView(PaintNativeView),
}
mod fast {
    pub(crate) mod rounded_clip {
        use super::super::*;
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Shape {
    pub(crate) bounds: Bounds<ScaledPixels>,
    pub(crate) radii: Corners<Size<ScaledPixels>>,
}

#[derive(Clone, Copy, Debug)]
pub(crate) enum ClipOperation {
    Begin(Shape),
    End,
}

    }
    // Fixture admits already-projected flat draw records (no clip operations).
    // Actual rounded compilation is not included in this isolated phase.
    pub(crate) mod rounded_clip_scene {
        pub(crate) fn compile(_: &mut crate::Scene) {}
    }
    pub(crate) mod scene {
use crate::{
    DrawOrder, MonochromeSprite, PaintSurface, PaintedPath, PolychromeSprite, Quad, Scene, Shadow,
    SubpixelSprite, Underline,
};
use std::mem;

#[derive(Default, PartialEq)]
pub(crate) enum ScenePurpose {
    #[default]
    Draw,
    RowRecording,
}

/// Room to sort a scene's primitives in, kept from one frame to the next so
/// that a frame does not allocate megabytes to put what it drew in order.
#[derive(Default)]
pub(crate) struct SortScratch {
    permutation: Permutation,
    shadows: Vec<Shadow>,
    quads: Vec<Quad>,
    paths: Vec<PaintedPath>,
    underlines: Vec<Underline>,
    monochrome_sprites: Vec<MonochromeSprite>,
    subpixel_sprites: Vec<SubpixelSprite>,
    polychrome_sprites: Vec<PolychromeSprite>,
    surfaces: Vec<PaintSurface>,
}

impl SortScratch {
    pub(crate) fn release_frame_resources(&mut self) {
        // Keep allocations for reuse without pinning the old scene's tiles
        // or surface images. An ordered successor might never gather again.
        self.paths.clear();
        self.surfaces.clear();
    }
}

/// The order to gather a kind of primitive in, and what working it out takes.
#[derive(Default)]
struct Permutation {
    /// The index of the primitive to put at each place.
    order: Vec<u32>,
    /// For each draw order, how many primitives have it, and then where the
    /// next of them goes.
    counts: Vec<u32>,
    /// Draw orders packed with indices, when they are too spread out to count.
    keys: Vec<u64>,
    /// Sprites' draw orders, textures and tiles packed with indices.
    wide_keys: Vec<u128>,
}

/// How much wider than the number of primitives their draw orders may spread
/// before [`sort_by_draw_order`] sorts them rather than counting them, so that
/// the counts are never much longer than the primitives.
const MAX_ORDERS_PER_PRIMITIVE: usize = 4;

/// Puts `items` in draw order, keeping the order they came in among those of
/// one draw order, as a stable sort does.
///
/// A primitive's draw order is one past the greatest among the primitives
/// before it that it overlaps, or its layer's, so a scene of thousands of
/// primitives has a few dozen of them. They are counted rather than compared:
/// one pass counts how many primitives have each order, the next puts each
/// where its order's run is up to. Orders spread wider than
/// [`MAX_ORDERS_PER_PRIMITIVE`] allows are sorted as packed keys instead. A
/// scene with no primitive out of order is left as it is.
fn sort_by_draw_order<T: Clone>(
    items: &mut Vec<T>,
    permutation: &mut Permutation,
    gathered: &mut Vec<T>,
    draw_order: impl Fn(&T) -> DrawOrder,
) {
    if items.len() < 2 {
        return;
    }
    let mut max = 0;
    let mut sorted = true;
    let mut previous = 0;
    for item in items.iter() {
        let order = draw_order(item);
        sorted &= order >= previous;
        previous = order;
        max = max.max(order);
    }
    if sorted {
        return;
    }
    let Permutation {
        order,
        counts,
        keys,
        ..
    } = permutation;
    if max as usize > items.len() * MAX_ORDERS_PER_PRIMITIVE {
        keys.clear();
        keys.extend(
            items
                .iter()
                .enumerate()
                .map(|(index, item)| (u64::from(draw_order(item)) << 32) | index as u64),
        );
        keys.sort_unstable();
        order.clear();
        order.extend(keys.iter().map(|&key| key as u32));
    } else {
        counts.clear();
        counts.resize(max as usize + 1, 0);
        for item in items.iter() {
            counts[draw_order(item) as usize] += 1;
        }
        let mut start = 0;
        for count in counts.iter_mut() {
            let primitives = *count;
            *count = start;
            start += primitives;
        }
        order.clear();
        order.resize(items.len(), 0);
        for (index, item) in items.iter().enumerate() {
            let next = &mut counts[draw_order(item) as usize];
            order[*next as usize] = index as u32;
            *next += 1;
        }
    }
    gather(items, order.iter().copied(), gathered);
}

struct SpriteRange {
    min_order: u64,
    min_tile: u64,
    width: u64,
    size: usize,
}

#[inline]
fn pack_sprite_keys<T>(
    items: &[T],
    keys: &mut Vec<u64>,
    key: &impl Fn(&T) -> (DrawOrder, u32, u32),
) -> Option<SpriteRange> {
    keys.clear();
    keys.reserve(items.len());
    let (_, first_texture, first_tile) = key(&items[0]);
    let mut texture_id_differences = 0;
    let mut texture_tile_offset_differences = 0;
    let mut min_tile = u32::MAX;
    let mut max_tile = 0;
    let mut min_order = u32::MAX;
    let mut max_order = 0;
    for (index, item) in items.iter().enumerate() {
        let (draw_order, texture, tile) = key(item);
        if draw_order >= 1 << 8 || texture >= 1 << 16 || tile >= 1 << 24 {
            return None;
        }
        texture_id_differences |= texture ^ first_texture;
        texture_tile_offset_differences |= (texture + first_tile) ^ (tile + first_texture);
        min_tile = min_tile.min(tile);
        max_tile = max_tile.max(tile);
        min_order = min_order.min(draw_order);
        max_order = max_order.max(draw_order);
        keys.push(
            (u64::from(draw_order) << 56)
                | (u64::from(texture) << 40)
                | (u64::from(tile) << 16)
                | index as u64,
        );
    }
    let width = u64::from(max_tile - min_tile + 1);
    let size = u64::from(max_order - min_order + 1) * width;
    let tile_order_preserves_texture_order =
        texture_id_differences == 0 || texture_tile_offset_differences == 0;
    if keys.len() < 1024 || !tile_order_preserves_texture_order || size > 8192 {
        return None;
    }
    Some(SpriteRange {
        min_order: u64::from(min_order),
        min_tile: u64::from(min_tile),
        width,
        size: size as usize,
    })
}

fn sprite_order(keys: &[u64], range: SpriteRange, counts: &mut Vec<u32>, order: &mut Vec<u32>) {
    let rank = |k: u64| {
        (((k >> 56) - range.min_order) * range.width + ((k >> 16) & 0xff_ffff) - range.min_tile)
            as usize
    };
    counts.clear();
    counts.resize(range.size, 0);
    for &k in keys {
        counts[rank(k)] += 1;
    }
    let mut start = 0;
    for n in counts.iter_mut() {
        let next = start + *n;
        *n = start;
        start = next;
    }
    order.resize(keys.len(), 0);
    for &k in keys {
        let n = &mut counts[rank(k)];
        order[*n as usize] = k as u16 as u32;
        *n += 1;
    }
}

/// Puts sprites in draw order, those of one draw order grouped by the atlas
/// texture they come from and then by tile, keeping the order they came in
/// among sprites of one tile, as a stable sort does.
///
/// The draw order, texture, tile and index of each sprite are packed into one
/// integer, so the sort compares integers lying next to each other rather
/// than reaching into a sprite for its key on every comparison. Sprites
/// already in that order are left as they are.
#[inline(never)]
fn sort_sprites<T: Clone>(
    items: &mut Vec<T>,
    permutation: &mut Permutation,
    gathered: &mut Vec<T>,
    key: impl Fn(&T) -> (DrawOrder, u32, u32),
) {
    if items.len() < 2 {
        return;
    }
    let Permutation {
        keys,
        wide_keys,
        counts,
        order,
    } = permutation;
    if items.len() <= usize::from(u16::MAX) + 1 {
        let range = pack_sprite_keys(items, keys, &key);
        if keys.len() == items.len() {
            if !keys.is_sorted() {
                if let Some(range) = range {
                    sprite_order(keys, range, counts, order);
                    gather(items, order.iter().copied(), gathered);
                    return;
                }
                keys.sort_unstable();
                gather(
                    items,
                    keys.iter().map(|&key| u32::from(key as u16)),
                    gathered,
                );
            }
            return;
        }
    }
    wide_keys.clear();
    wide_keys.extend(items.iter().enumerate().map(|(index, item)| {
        let (draw_order, texture, tile) = key(item);
        (u128::from(draw_order) << 96)
            | (u128::from(texture) << 64)
            | (u128::from(tile) << 32)
            | index as u128
    }));
    if wide_keys.is_sorted() {
        return;
    }
    wide_keys.sort_unstable();
    gather(items, wide_keys.iter().map(|&key| key as u32), gathered);
}

/// Puts the item at `order[i]` at place `i`.
///
/// Sorting indices and then gathering once moves each item a single time,
/// where sorting the items themselves moves them as often as the sort needs
/// to compare them — and these items are 112 to 168 bytes each.
fn gather<T: Clone>(items: &mut Vec<T>, order: impl Iterator<Item = u32>, gathered: &mut Vec<T>) {
    gathered.clear();
    gathered.extend(order.map(|index| items[index as usize].clone()));
    mem::swap(items, gathered);
}
/// What [`Scene::finish`] does: puts every primitive in drawing order.
/// Sprites of one order are grouped by the atlas texture they come from:
/// a batch draws from one texture, and tile ids, which each texture
/// numbers from zero, would interleave them.
#[inline]
pub(crate) fn sort_in_drawing_order(scene: &mut Scene) {
    crate::fast::rounded_clip_scene::compile(scene);
    let scratch = &mut scene.sort_scratch;
    macro_rules! sort {
        ($field:ident, $order:expr) => {
            sort_by_draw_order(
                &mut scene.$field,
                &mut scratch.permutation,
                &mut scratch.$field,
                $order,
            )
        };
    }
    macro_rules! sort_sprites {
        ($field:ident) => {
            sort_sprites(
                &mut scene.$field,
                &mut scratch.permutation,
                &mut scratch.$field,
                |sprite| {
                    (
                        sprite.order,
                        sprite.tile.texture_id.index,
                        sprite.tile.tile_id.0,
                    )
                },
            )
        };
    }
    sort!(shadows, |shadow: &Shadow| shadow.order);
    sort!(quads, |quad: &Quad| quad.order);
    sort!(paths, |path: &PaintedPath| path.order);
    sort!(underlines, |underline: &Underline| underline.order);
    sort_sprites!(monochrome_sprites);
    sort_sprites!(subpixel_sprites);
    sort_sprites!(polychrome_sprites);
    sort!(surfaces, |surface: &PaintSurface| surface.order);
}
        impl SortScratch {
            pub(crate) fn allocated_bytes(&self) -> usize {
                fn bytes<T>(v: &Vec<T>) -> usize { v.capacity() * std::mem::size_of::<T>() }
                bytes(&self.permutation.order) + bytes(&self.permutation.counts)
                    + bytes(&self.permutation.keys) + bytes(&self.permutation.wide_keys)
                    + bytes(&self.shadows) + bytes(&self.quads) + bytes(&self.paths)
                    + bytes(&self.underlines) + bytes(&self.monochrome_sprites)
                    + bytes(&self.subpixel_sprites) + bytes(&self.polychrome_sprites)
                    + bytes(&self.surfaces)
            }
        }
    }
}
#[derive(Default)]
pub struct Scene {
    pub(crate) paint_operations: Vec<PaintOperation>,
    pub shadows: Vec<Shadow>,
    pub quads: Vec<Quad>,
    pub paths: Vec<PaintedPath>,
    pub underlines: Vec<Underline>,
    pub monochrome_sprites: Vec<MonochromeSprite>,
    pub subpixel_sprites: Vec<SubpixelSprite>,
    pub polychrome_sprites: Vec<PolychromeSprite>,
    pub surfaces: Vec<PaintSurface>,
    pub native_views: Vec<PaintNativeView>,
    pub(crate) sort_scratch: fast::scene::SortScratch,
}
impl Scene {
    fn finish(&mut self) { fast::scene::sort_in_drawing_order(self); }
    fn clear(&mut self) {
        self.paint_operations.clear();
        self.shadows.clear();
        self.quads.clear();
        self.paths.clear();
        self.underlines.clear();
        self.monochrome_sprites.clear();
        self.subpixel_sprites.clear();
        self.polychrome_sprites.clear();
        self.surfaces.clear();
        self.native_views.clear();
        self.sort_scratch.release_frame_resources();
    }
}
/// A part of a layer's content.
#[derive(Clone)]
pub(crate) enum LayerPart {
    Scene {
        bounds: Option<Bounds<ScaledPixels>>,
        scene: Rc<Scene>,
    },
    Row {
        bounds: Option<Bounds<ScaledPixels>>,
        operations: Rc<Vec<PaintOperation>>,
    },
}
impl LayerPart {
    pub(crate) fn operations(&self) -> &[PaintOperation] {
        match self {
            Self::Scene { scene, .. } => &scene.paint_operations,
            Self::Row { operations, .. } => operations,
        }
    }

}
mod old {
use super::*;
#[derive(Clone, Default)]
pub struct LayerContent {
    parts: Rc<[LayerPart]>,
}
impl From<Scene> for LayerContent {
    fn from(scene: Scene) -> Self {
        Self::from(Rc::new(scene))
    }
}
impl From<Rc<Scene>> for LayerContent {
    fn from(scene: Rc<Scene>) -> Self {
        LayerContent {
            parts: Rc::new([LayerPart::Scene {
                bounds: None,
                scene,
            }]),
        }
    }
}
impl LayerContent {
    pub fn scene(&self) -> Option<&Scene> {
        match &*self.parts {
            [LayerPart::Scene { scene, .. }] => Some(scene),
            _ => None,
        }
    }

    pub fn ptr_eq(&self, other: &Self) -> bool {
        Rc::ptr_eq(&self.parts, &other.parts)
    }

    pub(crate) fn operations(&self) -> impl Iterator<Item = &PaintOperation> {
        self.parts.iter().flat_map(|part| part.operations().iter())
    }

}
}
mod new {
use super::*;
#[derive(Clone, Default)]
pub struct LayerContent {
    parts: Rc<[LayerPart]>,
}
impl From<Scene> for LayerContent {
    fn from(mut scene: Scene) -> Self {
        // Layer parts only expose an immutable scene. Sorting workspaces
        // belong to mutable, recycled frames, never to frozen content.
        scene.sort_scratch = Default::default();
        Self::from(Rc::new(scene))
    }
}
impl From<Rc<Scene>> for LayerContent {
    fn from(scene: Rc<Scene>) -> Self {
        LayerContent {
            parts: Rc::new([LayerPart::Scene {
                bounds: None,
                scene,
            }]),
        }
    }
}
impl LayerContent {
    pub fn scene(&self) -> Option<&Scene> {
        match &*self.parts {
            [LayerPart::Scene { scene, .. }] => Some(scene),
            _ => None,
        }
    }

    pub fn ptr_eq(&self, other: &Self) -> bool {
        Rc::ptr_eq(&self.parts, &other.parts)
    }

    pub(crate) fn operations(&self) -> impl Iterator<Item = &PaintOperation> {
        self.parts.iter().flat_map(|part| part.operations().iter())
    }

}
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Form { Mono, Subpixel, Poly, Mixed, Path, Root, Shared }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Pattern { Sorted, Interleaved, Wide, Sparse }
#[derive(Clone, Copy, Debug)]
struct Case { name: &'static str, n: usize, form: Form, pattern: Pattern, held: usize, drives: usize }
const CASES: &[Case] = &[
    Case { name:"empty", n:0, form:Form::Mono, pattern:Pattern::Sorted, held:1, drives:100000 },
    Case { name:"single", n:1, form:Form::Mono, pattern:Pattern::Sorted, held:1, drives:80000 },
    Case { name:"mono12-sorted", n:12, form:Form::Mono, pattern:Pattern::Sorted, held:1, drives:25000 },
    Case { name:"mono12-mixed", n:12, form:Form::Mono, pattern:Pattern::Interleaved, held:1, drives:25000 },
    Case { name:"mono64-sorted", n:64, form:Form::Mono, pattern:Pattern::Sorted, held:2, drives:6000 },
    Case { name:"mono64-mixed", n:64, form:Form::Mono, pattern:Pattern::Interleaved, held:2, drives:6000 },
    Case { name:"mono512-mixed", n:512, form:Form::Mono, pattern:Pattern::Interleaved, held:2, drives:800 },
    Case { name:"mono4096-sorted", n:4096, form:Form::Mono, pattern:Pattern::Sorted, held:2, drives:120 },
    Case { name:"mono4096-single-owner", n:4096, form:Form::Mono, pattern:Pattern::Interleaved, held:1, drives:120 },
    Case { name:"mono4096-mixed", n:4096, form:Form::Mono, pattern:Pattern::Interleaved, held:2, drives:120 },
    Case { name:"mono4096-held8-stress", n:4096, form:Form::Mono, pattern:Pattern::Interleaved, held:8, drives:120 },
    Case { name:"subpixel4096-mixed", n:4096, form:Form::Subpixel, pattern:Pattern::Interleaved, held:2, drives:120 },
    Case { name:"poly128-mixed", n:128, form:Form::Poly, pattern:Pattern::Interleaved, held:2, drives:3600 },
    Case { name:"poly128-wide-stress", n:128, form:Form::Poly, pattern:Pattern::Wide, held:2, drives:3600 },
    Case { name:"mixed4096", n:4096, form:Form::Mixed, pattern:Pattern::Interleaved, held:2, drives:120 },
    Case { name:"mixed4096-sparse-stress", n:4096, form:Form::Mixed, pattern:Pattern::Sparse, held:2, drives:120 },
    Case { name:"path2-owner-control", n:2, form:Form::Path, pattern:Pattern::Interleaved, held:1, drives:30000 },
    Case { name:"root4096-recycle", n:4096, form:Form::Root, pattern:Pattern::Interleaved, held:1, drives:120 },
    Case { name:"shared4096-owner", n:4096, form:Form::Shared, pattern:Pattern::Interleaved, held:2, drives:120 },
];

fn rect(x: f32, y: f32, w: f32, h: f32) -> Bounds<ScaledPixels> {
    Bounds {
        origin: Point { x: ScaledPixels(x), y: ScaledPixels(y) },
        size: Size { width: ScaledPixels(w), height: ScaledPixels(h) },
    }
}
fn tile(kind: AtlasTextureKind, texture: u32, index: u32) -> AtlasTile {
    AtlasTile { texture_id: AtlasTextureId { kind, index: texture }, tile_id: TileId(index),
        padding: 1, bounds: Bounds { origin: Point { x: DevicePixels((index % 64) as i32), y: DevicePixels(0) },
            size: Size { width: DevicePixels(7), height: DevicePixels(7) } } }
}

fn populate(scene: &mut Scene, case: Case) {
    let mask = ContentMask { bounds: rect(0.,0., 512., ((case.n / 64 + 1) * 8) as f32) };
    let color = Hsla { h:0.15, s:0.4, l:0.6, a:1. };
    for i in 0..case.n {
        let bounds = rect((i % 64 * 8) as f32, (i / 64 * 8) as f32, 7., 7.);
        let (order, texture, index) = match case.pattern {
            Pattern::Sorted => (0, 1, i as u32),
            Pattern::Interleaved => (
                if case.form == Form::Mixed { (i % 7) as u32 } else if case.form == Form::Path { (1 - i % 2) as u32 * 2 } else { 0 },
                1, ((i * 17) % 128) as u32),
            Pattern::Wide => (0, 0xF100_0000 + (i % 64) as u32, (i % 3) as u32),
            Pattern::Sparse => ((i % 7) as u32 * 10000, 1, ((i * 17) % 128) as u32),
        };
        let form = match case.form {
            Form::Mixed => match i % 3 { 0 => Form::Mono, 1 => Form::Subpixel, _ => Form::Mixed },
            Form::Root | Form::Shared => Form::Mono,
            f => f,
        };
        let primitive = match form {
            Form::Mono => {
                let s = MonochromeSprite { order, animation:SpriteAnimationId::NONE,
                    tile:tile(AtlasTextureKind::Monochrome,texture,index), bounds,
                    content_mask:mask, color, transformation:TransformationMatrix::unit() };
                scene.monochrome_sprites.push(s);
                Primitive::MonochromeSprite(s)
            }
            Form::Subpixel => {
                let s = SubpixelSprite { order, pad:0,
                    tile:tile(AtlasTextureKind::Subpixel,texture,index), bounds,
                    content_mask:mask, color, transformation:TransformationMatrix::unit() };
                scene.subpixel_sprites.push(s);
                Primitive::SubpixelSprite(s)
            }
            Form::Poly => {
                let s = PolychromeSprite { order,pad:0,
                    tile:tile(AtlasTextureKind::Polychrome,texture,index),grayscale:false.into(),opacity:1.,
                    bounds,content_mask:mask,corner_radii:Default::default() };
                scene.polychrome_sprites.push(s);
                Primitive::PolychromeSprite(s)
            }
            Form::Mixed => {
                let q = Quad { order,bounds,content_mask:mask,border_color:color,..Default::default() };
                scene.quads.push(q);
                Primitive::Quad(q)
            }
            Form::Path => {
                let p = PaintedPath { order,bounds,tiles:Rc::new(PathTiles {payload:vec![i as u8;32]}),
                    paint:PathPaint { bounds,content_mask:mask,color:Default::default(),even_odd:false.into(),pad:0 } };
                scene.paths.push(p.clone());
                Primitive::Path(p)
            }
            Form::Root | Form::Shared => unreachable!(),
        };
        scene.paint_operations.push(PaintOperation::Primitive(primitive));
    }
}
fn finished(case: Case) -> Scene {
    let mut scene = Scene::default();
    populate(&mut scene, case);
    scene.finish();
    scene
}

trait Frozen: Clone + From<Scene> + From<Rc<Scene>> {
    fn scene_ref(&self) -> &Scene;
    fn is_same(&self, other: &Self) -> bool;
    fn operation_signature(&self) -> Vec<String>;
}
macro_rules! frozen {
    ($type:ty) => {
        impl Frozen for $type {
            fn scene_ref(&self) -> &Scene { self.scene().unwrap() }
            fn is_same(&self, other: &Self) -> bool { self.ptr_eq(other) }
            fn operation_signature(&self) -> Vec<String> {
                self.operations().map(operation_signature).collect()
            }
        }
    }
}
frozen!(old::LayerContent);
frozen!(new::LayerContent);
fn freeze<F: Frozen>(scene: Scene, case: Case) -> F {
    if case.form == Form::Shared {
        F::from(Rc::new(scene))
    } else {
        F::from(scene)
    }
}
fn operation_signature(op: &PaintOperation) -> String {
    match op {
        PaintOperation::Primitive(p) => match p {
            Primitive::Shadow(x) => format!("shadow:{x:?}"),
            Primitive::Quad(x) => format!("quad:{x:?}"),
            Primitive::Path(x) => format!("path:{x:?}"),
            Primitive::Underline(x) => format!("underline:{x:?}"),
            Primitive::MonochromeSprite(x) => format!("mono:{x:?}"),
            Primitive::SubpixelSprite(x) => format!("subpixel:{x:?}"),
            Primitive::PolychromeSprite(x) => format!("poly:{x:?}"),
            Primitive::Surface(x) => format!("surface:{x:?}"),
            Primitive::NativeView(x) => format!("native:{x:?}"),
        },
        PaintOperation::StartLayer(x) => format!("start:{x:?}"),
        PaintOperation::EndLayer => "end".into(),
        PaintOperation::FastRoundedClip(x) => format!("clip:{x:?}"),
    }
}
fn output(scene: &Scene) -> Vec<String> {
    let mut out=Vec::new();
    macro_rules! fields { ($($name:ident),*) => { $(
        out.push(format!("{}:{:?}", stringify!($name),scene.$name)); )*
    }}
    fields!(shadows,quads,paths,underlines,monochrome_sprites,subpixel_sprites,
        polychrome_sprites,surfaces,native_views);
    out.extend(scene.paint_operations.iter().map(operation_signature));
    out
}
fn typed_bytes(scene: &Scene) -> usize {
    fn bytes<T>(v:&Vec<T>)->usize { v.capacity()*std::mem::size_of::<T>() }
    bytes(&scene.paint_operations)+bytes(&scene.shadows)+bytes(&scene.quads)+bytes(&scene.paths)
        +bytes(&scene.underlines)+bytes(&scene.monochrome_sprites)+bytes(&scene.subpixel_sprites)
        +bytes(&scene.polychrome_sprites)+bytes(&scene.surfaces)+bytes(&scene.native_views)
}
fn digest(scene: &Scene)->u64 {
    // Only representative records in timing. Untimed parity compares every
    // field of every primitive and replay operation; black_box keeps owner live.
    black_box(scene);
    let mut d=scene.paint_operations.len() as u64;
    if let Some(s)=scene.monochrome_sprites.last(){d=d.wrapping_add(s.tile.tile_id.0 as u64)}
    if let Some(s)=scene.subpixel_sprites.last(){d=d.wrapping_add(s.tile.tile_id.0 as u64)}
    if let Some(s)=scene.polychrome_sprites.last(){d=d.wrapping_add(s.tile.tile_id.0 as u64)}
    if let Some(q)=scene.quads.last(){d=d.wrapping_add(q.order as u64)}
    if let Some(p)=scene.paths.last(){d=d.wrapping_add(p.order as u64)}
    d
}
fn check_case(case:Case) {
    let a=finished(case);
    let b=finished(case);
    assert_eq!(output(&a),output(&b));
    let before=a.sort_scratch.allocated_bytes();
    assert_eq!(before,b.sort_scratch.allocated_bytes());
    if case.form==Form::Root {
        let mut b=b;
        let bytes=before;
        b.clear();
        assert_eq!(b.sort_scratch.allocated_bytes(),bytes);
        populate(&mut b,case);
        b.finish();
        assert_eq!(output(&a),output(&b));
        println!("PARITY,{},{},{},{},{}",case.name,typed_bytes(&a),bytes,bytes,digest(&a));
        return;
    }
    let a=freeze::<old::LayerContent>(a,case);
    let b=freeze::<new::LayerContent>(b,case);
    assert_eq!(output(a.scene_ref()),output(b.scene_ref()));
    assert_eq!(a.operation_signature(),b.operation_signature());
    assert_eq!(typed_bytes(a.scene_ref()),typed_bytes(b.scene_ref()));
    assert_eq!(a.scene_ref().sort_scratch.allocated_bytes(),before);
    assert_eq!(b.scene_ref().sort_scratch.allocated_bytes(),
        if case.form==Form::Shared {before} else {0});
    assert!(a.is_same(&a.clone())&&b.is_same(&b.clone()));
    println!("PARITY,{},{},{},{},{}",case.name,typed_bytes(a.scene_ref()),
        before,b.scene_ref().sort_scratch.allocated_bytes(),digest(a.scene_ref()));
}
fn owner_control() {
    let case=*CASES.iter().find(|c|c.form==Form::Path).unwrap();
    let a=finished(case);let b=finished(case);
    let aw=Rc::downgrade(&a.paths[1].tiles);let bw=Rc::downgrade(&b.paths[1].tiles);
    assert_eq!((aw.strong_count(),bw.strong_count()),(3,3)); // typed + replay + scratch
    let a=old::LayerContent::from(a);let b=new::LayerContent::from(b);
    assert_eq!((aw.strong_count(),bw.strong_count()),(3,2));
    let ac=a.clone();let bc=b.clone();drop(a);drop(b);
    assert_eq!((aw.strong_count(),bw.strong_count()),(3,2));
    drop(ac);drop(bc);
    assert!(aw.upgrade().is_none()&&bw.upgrade().is_none());
    // Shared Rc conversion never mutates the original scene, even if the
    // owner passed into the conversion is unique by the time of call.
    let src=Rc::new(finished(*CASES.iter().find(|c|c.name=="shared4096-owner").unwrap()));
    let bytes=src.sort_scratch.allocated_bytes();
    assert!(bytes>0);
    let c=new::LayerContent::from(src.clone());
    assert!(std::ptr::eq(c.scene().unwrap(),src.as_ref()));
    assert_eq!(src.sort_scratch.allocated_bytes(),bytes);
    drop(src);assert_eq!(c.scene().unwrap().sort_scratch.allocated_bytes(),bytes);
}
fn run_owner<F:Frozen>(case:Case)->u64 {
    let mut held=VecDeque::<F>::with_capacity(case.held+1);
    let mut total=0u64;
    for _ in 0..case.drives {
        let owner=freeze::<F>(finished(case),case);
        total=total.wrapping_add(digest(owner.scene_ref()));
        held.push_back(owner);
        if held.len()>case.held { drop(held.pop_front()); }
        black_box(&held);
    }
    drop(held);
    total
}
fn run_root(case:Case)->u64 {
    let mut scene=Scene::default();
    let mut total=0u64;
    for _ in 0..case.drives {
        populate(&mut scene,case);scene.finish();
        total=total.wrapping_add(digest(&scene));scene.clear();black_box(&scene);
    }
    total
}
fn process_cpu_ns()->u128 {
    let t=rustix::time::clock_gettime(rustix::time::ClockId::ProcessCPUTime);
    (t.tv_sec as u128)*1_000_000_000+t.tv_nsec as u128
}
fn bench(case:Case,new_arm:bool) {
    let cpu0=process_cpu_ns();let wall0=Instant::now();
    let total=if case.form==Form::Root {run_root(black_box(case))}
        else if new_arm {run_owner::<new::LayerContent>(black_box(case))}
        else {run_owner::<old::LayerContent>(black_box(case))};
    let wall=wall0.elapsed().as_nanos();let cpu=process_cpu_ns()-cpu0;
    println!("BENCH,{},{},{},{},{},{}",case.name,u8::from(new_arm),case.drives,cpu,wall,black_box(total));
}
fn proc_value(text:&str,key:&str)->u64 {
    text.lines().find_map(|line| {
        let (k,v)=line.split_once(':')?;
        if k==key {v.split_whitespace().next()?.parse().ok()} else {None}
    }).expect("required Linux proc counter")
}
fn mem()->(u64,u64,u64) {
    let roll=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
    let status=std::fs::read_to_string("/proc/self/status").unwrap();
    (proc_value(&roll,"Pss_Anon"),proc_value(&roll,"Rss"),proc_value(&status,"VmHWM"))
}
fn memory<F:Frozen>(case:Case,arm:u8) {
    assert!(case.form!=Form::Root);
    let (pa0,r0,h0)=mem();
    let v:Vec<F>=(0..case.held).map(|_|freeze::<F>(finished(case),case)).collect();
    let scratch=v.iter().map(|x|x.scene_ref().sort_scratch.allocated_bytes()).sum::<usize>();
    let typed=v.iter().map(|x|typed_bytes(x.scene_ref())).sum::<usize>();
    let d=v.iter().map(|x|digest(x.scene_ref())).sum::<u64>();
    let (pa1,r1,h1)=mem();black_box(&v);
    drop(v);let (pa2,r2,h2)=mem();
    println!("MEM,{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",case.name,arm,case.held,scratch,
        typed,pa0,r0,h0,pa1,r1,h1,pa2,r2,h2,black_box(d));
}
fn main() {
    let args:Vec<String>=std::env::args().collect();
    match args.get(1).map(String::as_str) {
        Some("list") => {for c in CASES {println!("{},{},{},{}",c.name,c.n,c.held,c.drives);}},
        Some("parity") => {
            println!("LAYOUT,{},{},{},{},{},{},{}",std::mem::size_of::<MonochromeSprite>(),
                std::mem::size_of::<SubpixelSprite>(),std::mem::size_of::<PolychromeSprite>(),
                std::mem::size_of::<Quad>(),std::mem::size_of::<PaintOperation>(),
                std::mem::size_of::<fast::scene::SortScratch>(),std::mem::size_of::<old::LayerContent>());
            for &c in CASES {check_case(c)}
            owner_control();println!("OWNER_CONTROLS_PASS");
        }
        Some("bench")|Some("memory") => {
            assert_eq!(args.len(),4);
            let case=*CASES.iter().find(|c|c.name==args[2]).expect("case");
            let arm=match args[3].as_str(){"A"=>false,"B"=>true,_=>panic!("arm")};
            if args[1]=="bench" {bench(case,arm)} else if arm {memory::<new::LayerContent>(case,1)}
                else {memory::<old::LayerContent>(case,0)}
        }
        _=>panic!("list | parity | bench CASE A/B | memory CASE A/B"),
    }
}
