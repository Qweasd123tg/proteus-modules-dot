use gpui_kit::*;
use gpui_kit::component::ActiveTheme as _;
use std::{hint::black_box,cell::Cell};
#[derive(Clone,Copy)] enum Direction{Row,Column}
#[derive(Clone,Copy)] enum Gap{None,Small,Medium,Large}
#[derive(Clone,Copy,PartialEq)] enum TextSize{Small,Normal,Large}
#[derive(Clone,Copy,PartialEq)] enum PopupWidth{FitContent,Fixed}
struct PopupLayout{width:PopupWidth}
struct Choice{label:String,group:Option<String>}
struct Segment{cells:usize}
#[allow(dead_code)] enum Node{
 Stack {direction:Direction,gap:Gap,children:Vec<Node>,transition:Option<String>,popup_layout:Option<PopupLayout>},
 Picker{title:Option<String>,placeholder:String,options:Vec<Choice>,search:bool,back_action:Option<String>,empty:String},
 Text{text:String,size:TextSize,mono:bool},
 Cells{columns:usize,legend:bool,segments:Vec<Segment>},
 Progress{label:Option<String>},
 Button{label:String,icon:Option<String>,menu:Vec<String>},
 Select{label:String},Disclosure{label:String},
 Steps{options:Vec<String>,selected:Option<usize>,empty_label:Option<String>},
 Divider{},Unknown,
}
struct DeclarativeView{root:Node, root_revision:u64}
impl DeclarativeView{fn popup_tree(&self)->Option<&Node>{Some(&self.root)}}
mod prefs{use super::*;pub fn scaled(value:f32)->Rems{rems(value/16.)}}
mod cells{use super::*;pub fn grid_width(columns:usize,segments:&[Segment],length:impl Fn(f32)->Pixels)->Pixels{let count=segments.iter().map(|segment|segment.cells).sum::<usize>();let columns=count.min(columns.max(1));length(14.)*columns as f32+length(3.)*columns.saturating_sub(1)as f32}}
mod old;
mod new;
fn stack(direction:Direction,gap:Gap,children:Vec<Node>)->Node{Node::Stack{direction,gap,children,transition:None,popup_layout:None}}
fn text(s:&str)->Node{Node::Text{text:s.to_owned(),size:TextSize::Normal,mono:false}}
fn button(s:&str)->Node{Node::Button{label:s.to_owned(),icon:Some("git-branch-plus".into()),menu:vec![]}}
fn git(n:usize)->Node{stack(Direction::Column,Gap::Small,vec![text("Переключить ветку"),Node::Picker{title:None,placeholder:"Поиск Branch".into(),options:(0..n).map(|i|Choice{label:format!("branch-{i:04x}"),group:None}).collect(),search:true,back_action:None,empty:"Подходящих Branch нет".into()},button("New Branch…")])}
fn cpu()->u64 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime); t.tv_sec as u64*1_000_000_000+t.tv_nsec as u64}
fn random_tree(seed:&mut u64,depth:usize)->Node{let mut rand=||{*seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1);(*seed>>32) as usize};let n=rand();let s=match n%8{0=>"".to_owned(),1=>"x".repeat(1025),2=>"\n\r\na\n".to_owned(),3=>"🦀текст".repeat(1+n%30),_=>"line".repeat(n%80)};match n%12{0 if depth<2=>stack(Direction::Row,Gap::Small,(0..n%3+1).map(|_|random_tree(seed,depth+1)).collect()),1 if depth<2=>stack(Direction::Column,Gap::Large,(0..n%4+1).map(|_|random_tree(seed,depth+1)).collect()),2=>Node::Unknown,3=>Node::Cells{columns:n%25,legend:n%3==0,segments:vec![Segment{cells:n%50}]},4=>Node::Progress{label:(n%5==0).then(||s)},5=>Node::Select{label:s},6=>Node::Disclosure{label:s},7=>Node::Steps{options:vec![String::new();n%11],selected:(n%2==0).then_some(0),empty_label:Some(s)},8=>Node::Divider{},9=>git(n%25),10=>button(&s),_=>Node::Text{text:s,size:if n%2==0{TextSize::Small}else{TextSize::Large},mono:n%3==0}}}
fn main(){let platform=gpui_platform_linux::current_platform(true);let mut app=TestAppContext::build_with_text_system(TestDispatcher::new(0),None,platform.text_system());app.update(gpui_kit::init);let win=app.add_empty_window();win.update(|w,cx|{
 let mut seed=1;let limits=[300.,299.,250.,100.,0.,1.,20.,500.,240.,960.,192.,193.,320.,300.,-0.,f32::INFINITY,-1.,f32::NAN,250.];
 for i in 0..1000 { let state=DeclarativeView{root:random_tree(&mut seed,0),root_revision:i};let mut old=old::Width::default();let mut new=new::Width::default();for limit in limits {let a=f32::from(old.fit(&state,px(limit),w,cx));let b=f32::from(new.fit(&state,px(limit),w,cx));assert!(a.to_bits()==b.to_bits() || a.is_nan()&&b.is_nan(),"fixture {i} limit{limit}: {a:?} {b:?}")}}
 // Direct no-content-change same-cap hit after warmup, and fresh-fit
 // controls without any narrow resize, including repeated changed revision.
 for n in [1,16,100,1000] {let mut state=DeclarativeView{root:git(n),root_revision:1};for (kind,nops) in [("warm-hit",100000),("new-root",1000/n+10)]{for pair in 0..9 {let mut run=|newer:bool| {let t;let mut old=old::Width::default(); let mut new=new::Width::default();if newer{black_box(new.fit(&state,px(300.),w,cx));}else{black_box(old.fit(&state,px(300.),w,cx));}t=cpu();for i in 0..nops {if kind=="new-root"{state.root_revision=(i+100) as u64;}if newer{black_box(new.fit(black_box(&state),px(300.),w,cx));}else{black_box(old.fit(black_box(&state),px(300.),w,cx));}}(cpu()-t)as f64/1000./nops as f64};let(a,b,c)=if pair%2==0{(run(false),run(true),run(false))}else{let b=run(true);let a=run(false);let c=run(false);(a,b,c)};println!("{kind} n{n} pair{pair} A{a:.6} B{b:.6} A2{c:.6}");}}}
 println!("1000 randomized tree limit sequences exact bits incl invalid caps, changed revision and ordinary controls")});}
