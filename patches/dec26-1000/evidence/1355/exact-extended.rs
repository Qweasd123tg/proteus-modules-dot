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
struct Fixture{new:bool,text:SharedString,width:f32,mode:u8,scale:f32,rem:f32}
impl Render for Fixture{fn render(&mut self,w:&mut Window,_:&mut Context<Self>)->impl IntoElement{
 w.set_rem_size(px(self.rem));w.set_scale_factor(self.scale);
 let highlights=if self.mode==4&&self.text.len()>=3&&self.text.is_char_boundary(3) {vec![(0..3,HighlightStyle{color:Some(rgb(0x33aa55).into()),font_weight:Some(FontWeight::BOLD),..Default::default()})]}else{Vec::new()};
 let mut body=gpui_base::h_flex().flex_1().min_w_0().pl_2().gap_2().whitespace_nowrap().child(code(self.new,"line".into(),self.text.clone(),highlights.into_iter())).child(div().flex_none().text_color(rgb(0x888888)).child("No new line"));
 if self.mode==1{body=body.text_align(TextAlign::Center);}
 if self.mode==2{body=body.whitespace_normal();}
 if self.mode==3{body=body.underline();}
 if self.mode==5{body.text_style().background_color=Some(rgb(0x889944).into());} if self.mode==6{body=body.line_through();} if self.mode==7{body=body.text_ellipsis();}
 div().size_full().bg(rgb(0xeeeeee)).text_color(rgb(0x123456)).font_family("DejaVu Sans Mono").text_size(px(12.)).child(TextSelectionLayer).child(gpui_base::h_flex().w(px(self.width)).h(px(28.)).flex_none().child(gpui_base::h_flex().flex_1().flex_basis(px(0.)).min_w_0().h_full().overflow_hidden().border_l_2().border_color(rgb(0x33aa55)).child(div().flex_none().w(px(44.)).pr_2().text_right().child("1")).child(div().flex_none().w(px(44.)).pr_2().text_right().child("1")).child(body)))
}}
fn scene(w:&Window)->Vec<String>{let scene=w.painted_scene();let mut out=Vec::new();
 for p in &scene.monochrome_sprites{if p.color.a==0.||p.bounds.intersect(&p.content_mask.bounds).is_empty(){continue;}out.push(format!("mono {:?} {:?} {:?} {:?} {:?}",p.bounds,p.content_mask.bounds,p.color,p.transformation,p.tile.bounds.size));}
 for p in &scene.subpixel_sprites{if p.color.a==0.||p.bounds.intersect(&p.content_mask.bounds).is_empty(){continue;}out.push(format!("sub {:?} {:?} {:?} {:?} {:?}",p.bounds,p.content_mask.bounds,p.color,p.transformation,p.tile.bounds.size));}
 for p in &scene.polychrome_sprites{if p.opacity==0.||p.bounds.intersect(&p.content_mask.bounds).is_empty(){continue;}out.push(format!("poly {:?} {:?} {:?} {:?}",p.bounds,p.content_mask.bounds,p.opacity,p.tile.bounds.size));}
 for p in &scene.quads{if p.bounds.intersect(&p.content_mask.bounds).is_empty(){continue;}out.push(format!("quad {:?} {:?} {:?} {:?} {:?}",p.bounds,p.content_mask.bounds,p.background,p.border_color,p.border_widths));}
 for p in &scene.underlines{if p.color.a==0.||p.bounds.intersect(&p.content_mask.bounds).is_empty(){continue;}out.push(format!("underline {:?} {:?} {:?} {:?}",p.bounds,p.content_mask.bounds,p.color,p.thickness));}
 out.sort_unstable();out
}
fn run(new:bool,text:&str,width:f32,mode:u8,scale:f32,rem:f32)->(Vec<String>,String,Vec<String>,(usize,usize)){
 let p=gpui_platform_linux::current_platform(true);let mut app=TestAppContext::build_with_text_system(TestDispatcher::new(0),None,p.text_system());app.update(gpui_base::init);let (_,cx)=app.add_window_view(|_,_|Fixture{new,text:text.into(),width,mode,scale,rem});DECISION.with(|d|d.set((0,0)));
 let a=cx.update(|w,cx|{w.draw(cx).clear(cx);scene(w)});
 cx.simulate_mouse_down(point(px(101.),px(12.)),MouseButton::Left,Modifiers::default());cx.simulate_mouse_move(point(px(width-2.),px(12.)),Some(MouseButton::Left),Modifiers::default());cx.simulate_mouse_up(point(px(width-2.),px(12.)),MouseButton::Left,Modifiers::default());
 let (selected,b)=cx.update(|w,cx|{w.draw(cx).clear(cx);(TextSelection::selected_text(w,cx),scene(w))});(a,selected,b,DECISION.with(Cell::get))
}
fn main(){let mut fail=0;let mut n=0;let mut decisions=(0,0);let text=["fn alpha(a: i32) -> i32 { a + 1 }".to_owned(),"λ привет 世界".to_owned(),"hello 🦀 keycap 1\u{fe0f}\u{20e3} end".to_owned(),"".to_owned(),"long->==".repeat(160)];
 for width in [132.,320.] {for mode in 5..8 {for (scale,rem) in [(1.,16.),(1.25,17.6)] {for text in &text {let a=run(false,text,width,mode,scale,rem);let b=run(true,text,width,mode,scale,rem);decisions.0+=b.3.0;decisions.1+=b.3.1;n+=1;if a.0!=b.0||a.1!=b.1||a.2!=b.2{fail+=1;if fail<=8{println!("FAIL width{width} mode{mode} scale{scale} text {:?} geom{}/{} selected {:?}/{:?} after{}/{} decisions {:?}",&text[..text.floor_char_boundary(36)],a.0.len(),b.0.len(),a.1,b.1,a.2.len(),b.2.len(),b.3);for (x,y) in a.0.iter().zip(b.0.iter()).filter(|(x,y)|x!=y).take(2){println!("{x} vs {y}");}}}}}}}println!("cases {n} differences {fail} decisions {decisions:?}");}
