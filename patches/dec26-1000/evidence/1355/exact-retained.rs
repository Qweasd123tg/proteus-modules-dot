use gpui::*;use gpui::prelude::FluentBuilder;use gpui_base::{SelectableText,StyledExt as _,ElementExt as _, TextSelectionLayer,TextSelection};
use std::ops::Range;
use std::cell::Cell;
thread_local!{static DECISION:Cell<(usize,usize)>=Cell::new((0,0));}
type Span=(Range<usize>,HighlightStyle);
fn overlay(id:ElementId,text:SharedString,highlights:impl Iterator<Item=Span>)->Div {
 div().relative().child(SelectableText::new(id,text.clone()).text_style(TextStyleRefinement{color:Some(transparent_black()),..Default::default()})).child(div().absolute().top_0().left_0().child(StyledText::new(text).with_highlights(highlights)))
}
mod gpui_kit {pub use gpui::*;pub use gpui_base as base;}
mod candidate {
    use super::{gpui_kit,Span,SharedString,App};
    use gpui_kit::*;
pub(super) fn code(
    id: gpui_kit::ElementId,
    text: SharedString,
    mut highlights: impl Iterator<Item = Span>,
) -> gpui_kit::AnyElement {
    use gpui_kit::IntoElement as _;
    if let Some(first) = highlights.next() {
        // Highlight runs can change font metrics, not just color. Preserve the
        // independent selection layout for every highlighted line.
        return overlay(id, text, std::iter::once(first).chain(highlights)).into_any_element();
    }
    PlainCode { id, text }.into_any_element()
}

#[derive(gpui_kit::IntoElement)]
struct PlainCode {
    id: gpui_kit::ElementId,
    text: SharedString,
}

impl gpui_kit::RenderOnce for PlainCode {
    fn render(self, window: &mut gpui_kit::Window, _: &mut App) -> impl gpui_kit::IntoElement {
        use gpui_kit::base::SelectableText;
        use gpui_kit::*;
        // Resolve the inherited style at layout, not when constructing the row.
        // The old overlay duplicates decorations, and overflow/alignment can
        // make an absolute child differ from the selection's normal flow.
        let style = window.text_style();
        let shared = style.background_color.is_none()
            && style.underline.is_none()
            && style.strikethrough.is_none()
            && style.text_align == TextAlign::Left
            && style.white_space == WhiteSpace::Nowrap
            && style.text_overflow.is_none()
            && style.line_clamp.is_none()
            && !self.text.contains('\n')
            && {
                // A transparent text run still paints color glyphs. Consult the
                // actual font layout, rather than guessing from codepoints. This
                // cached line uses the same font run as the painting element.
                let layout = window.text_system().layout_line(
                    self.text.clone(),
                    style.font_size.to_pixels(window.rem_size()),
                    &[style.to_run(self.text.len())],
                    None,
                );
                !layout
                    .runs
                    .iter()
                    .flat_map(|run| run.glyphs.iter())
                    .any(|glyph| glyph.is_emoji)
            };
        if shared {
            div()
                .relative()
                .child(SelectableText::new(self.id, self.text))
        } else {
            overlay(self.id, self.text, std::iter::empty())
        }
    }
}

fn overlay(
    id: gpui_kit::ElementId,
    text: SharedString,
    highlights: impl Iterator<Item = Span>,
) -> gpui_kit::Div {
    use gpui_kit::base::SelectableText;
    use gpui_kit::*;
    // The native selection run owns hit testing and copy. The transparent
    // foreground allows the styled text above it to retain syntax colors.
    div()
        .relative()
        .child(
            SelectableText::new(id, text.clone()).text_style(TextStyleRefinement {
                color: Some(transparent_black()),
                ..Default::default()
            }),
        )
        .child(
            div()
                .absolute()
                .top_0()
                .left_0()
                .child(StyledText::new(text).with_highlights(highlights)),
        )
}


}
fn code(new:bool,id:ElementId,text:SharedString,highlights:impl Iterator<Item=Span>)->AnyElement{
 if new {candidate::code(id,text,highlights)} else {overlay(id,text,highlights).into_any_element()}
}
struct Fixture{new:bool,state:ListState}
impl Render for Fixture{fn render(&mut self,w:&mut Window,_:&mut Context<Self>)->impl IntoElement{
 w.set_scale_factor(1.25);w.set_rem_size(px(17.6));let new=self.new;
 div().size_full().bg(rgb(0xffffff)).text_color(rgb(0x123456)).font_family("DejaVu Sans Mono").text_size(px(12.)).child(TextSelectionLayer).child(list(self.state.clone(),move|i,_,_|{
 gpui_base::v_flex().w_full().children((0..20).map(move|j|{
 let text=match (i+j)%4{0=>format!("short-{i}-{j}"),1=>format!("длинный текст 🐙 {i} {j}"),2=>format!("ascii and text long here {i}-{j}"),_=>"long label — abc def".repeat(30)+&format!("-{i}-{j}")};
 let highlights=if j%5==0&&text.is_char_boundary(3){vec![(0..3,HighlightStyle{color:Some(rgb(0x33aa55).into()),font_weight:Some(FontWeight::BOLD),..Default::default()})]}else{vec![]};
 gpui_base::h_flex().w_full().h(px(28.)).flex_none().overflow_hidden().child(div().flex_none().w(px(44.)).text_right().child(format!("{j}"))).child(gpui_base::h_flex().flex_1().min_w_0().pl_2().gap_2().whitespace_nowrap().child(code(new,ElementId::Name(format!("line-{i}-{j}").into()),text.into(),highlights.into_iter())))
 })).into_any_element()
 }).with_raster_tiles(true).size_full())
}}
fn moved(b:Bounds<ScaledPixels>,d:Point<ScaledPixels>)->Bounds<ScaledPixels>{Bounds{origin:b.origin+d,size:b.size}}
fn describe(scene:&Scene,delta:Point<ScaledPixels>,parent:Option<Bounds<ScaledPixels>>,out:&mut Vec<String>){
 let bmask=|b:Bounds<ScaledPixels>|{let b=moved(b,delta);parent.map_or(b,|p|b.intersect(&p))};
 for p in &scene.quads{let b=moved(p.bounds,delta);let m=bmask(p.content_mask.bounds);let visible=b.intersect(&m);if visible.is_empty(){continue;}out.push(format!("quad {b:?} {visible:?} {:?} {:?} {:?}",p.background,p.border_color,p.border_widths));}
 for p in &scene.underlines{let b=moved(p.bounds,delta);let m=bmask(p.content_mask.bounds);let visible=b.intersect(&m);if visible.is_empty()||p.color.a==0.{continue;}out.push(format!("underline {b:?} {visible:?} {:?} {:?}",p.color,p.thickness));}
 for p in &scene.monochrome_sprites{let b=moved(p.bounds,delta);let m=bmask(p.content_mask.bounds);let visible=b.intersect(&m);if visible.is_empty()||p.color.a==0.{continue;}out.push(format!("mono {b:?} {visible:?} {:?} {:?}",p.color,p.tile.bounds.size));}
 for p in &scene.subpixel_sprites{let b=moved(p.bounds,delta);let m=bmask(p.content_mask.bounds);let visible=b.intersect(&m);if visible.is_empty()||p.color.a==0.{continue;}out.push(format!("sub {b:?} {visible:?} {:?} {:?}",p.color,p.tile.bounds.size));}
 for p in &scene.polychrome_sprites{let b=moved(p.bounds,delta);let m=bmask(p.content_mask.bounds);let visible=b.intersect(&m);if visible.is_empty(){continue;}
   if let Some((key,coord))=decode_layer_tile(p.tile.texture_id,p.tile.tile_id){let frame=scene.layers.frames.iter().find(|f|f.key==key).expect("layer frame");let content=frame.tile_scene(coord);describe(&content,b.origin,Some(visible),out)}else{out.push(format!("poly {b:?} {visible:?} {:?} {:?}",p.opacity,p.tile.bounds.size));}
 }
}

fn run(new:bool)->Vec<(Vec<String>,String,usize)>{
 let p=gpui_platform_linux::current_platform(true);let mut app=TestAppContext::build_with_text_system(TestDispatcher::new(0),None,p.text_system());app.update(gpui_base::init);let state=ListState::new(3,ListAlignment::Top,px(400.));
 let h=app.open_window(size(px(320.),px(150.)),|w,_|{w.set_view_retention(true);w.set_scroll_layers(true);Fixture{new,state:state.clone()}});
 app.update_window(h.into(),|_,w,cx|w.draw(cx).clear(cx)).unwrap();let mut result=Vec::new();
 let mut v=VisualTestContext::from_window(h.into(),&app);
 v.simulate_mouse_down(point(px(55.),px(12.)),MouseButton::Left,Modifiers::default());v.simulate_mouse_move(point(px(160.),px(66.)),Some(MouseButton::Left),Modifiers::default());v.simulate_mouse_up(point(px(160.),px(66.)),MouseButton::Left,Modifiers::default());
 for delta in [0.,5.,5.,5.,5.,5.,5.,5.,80.,180.,-160.,500.,-450.,-200.]{state.scroll_by(px(delta));app.update_window(h.into(),|root,w,cx|state.notify_scrolled(root.entity_id(),w,cx)).unwrap();let (mut glyphs,selected,layers)=app.update_window(h.into(),|_,w,cx|{let scene=w.painted_scene();let mut glyphs=Vec::new();describe(scene,point(ScaledPixels(0.),ScaledPixels(0.)),None,&mut glyphs);let layers=scene.layers.frames.len();(glyphs,TextSelection::selected_text(w,cx),layers)}).unwrap();glyphs.sort_unstable();result.push((glyphs,selected,layers));}
 result
}
fn main(){let a=run(false);let b=run(true);let mut fail=0;let mut layered=0;for (i,(a,b)) in a.iter().zip(b.iter()).enumerate(){if a.2>0&&b.2>0{layered+=1;}println!("frame{i} layers {}/{} visible glyphs {}/{} selected {:?}/{:?}",a.2,b.2,a.0.len(),b.0.len(),a.1,b.1);if a.0!=b.0||a.1!=b.1{fail+=1;for (x,y) in a.0.iter().zip(b.0.iter()).filter(|(x,y)|x!=y).take(2){println!("mismatch: {x} vs {y}");}}}println!("fail={fail} layered={layered}");}
