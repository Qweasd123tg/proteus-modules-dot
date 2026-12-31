#![allow(dead_code)]
extern crate alacritty_terminal;
#[path="new/crates/terminal/src/screen.rs"] mod screen;
#[path="new/crates/terminal/src/alacritty_screen.rs"] mod alacritty_screen;
#[derive(Clone,Copy)]struct Grid{pub columns:usize,pub rows:usize}
impl Grid{fn new(columns:usize,rows:usize)->Self{Self{columns,rows}}}
impl alacritty_terminal::grid::Dimensions for Grid{
 fn total_lines(&self)->usize{self.rows}
 fn screen_lines(&self)->usize{self.rows}
 fn columns(&self)->usize{self.columns}
}
#[path="old/crates/terminal/src/alacritty_screen.rs"] mod baseline;
#[test]
fn random_damage_matches_full_snapshot(){
 use alacritty_terminal::{event::VoidListener,term::{Config,Term},vte::ansi::Processor,grid::{Scroll,Dimensions}};
 let mut term=Term::new(Config{scrolling_history:64,..Default::default()},&Grid::new(24,8),VoidListener);
 let mut frames=alacritty_screen::Frames::default();
 let mut parser:Processor=Processor::new();
 let mut base=screen::Base::DEFAULT;
 let mut rng=0x75cb12d3u64;
 fn next(x:&mut u64)->usize{*x^=*x<<13;*x^=*x>>7;*x^=*x<<17;*x as usize}
 let sequences:&[&[u8]]=&[
 b"one two",b"\r\n",b"\x08",b"\t",b"\x1b[2J",b"\x1b[0J",b"\x1b[1J",b"\x1b[3J",b"\x1b[K",b"\x1b[1K",b"\x1b[2K",
 b"\x1b[3;4H",b"\x1b[1A",b"\x1b[1B",b"\x1b[2C",b"\x1b[2D",b"\x1b[4@",b"\x1b[3P",b"\x1b[2X",b"\x1b[2L",b"\x1b[2M",
 b"\x1b[2S",b"\x1b[3T",b"\x1b[2;6r",b"\x1b[r",b"\x1b[4h",b"\x1b[4l",b"\x1b[?1049h",b"\x1b[?1049l",b"\x1b[?25h",b"\x1b[?25l",
 b"\x1b[31mred\x1b[0m",b"\x1b[48;2;12;34;56m  \x1b[0m",b"\x1b[7mrev\x1b[0m",b"\x1b[8mhidden\x1b[0m",b"\x1b[4;9m  \x1b[0m",
 "界e\u{301}👩🏽‍💻".as_bytes(),b"\x1b[38;5;201mX\x1b[0m",b"\x1b]4;1;rgb:12/34/56\x07",b"\x1b]104;1\x07",b"\x1b]10;rgb:11/22/33\x07",b"\x1b]11;rgb:55/66/77\x07",b"\x1b]110\x07",b"\x1b]111\x07",b"\x1b]0;title\x07",b"\x1bc",
 b"\x1b7", b"\x1b8", b"\x1b[?6h",b"\x1b[?6l",b"\x1b[?7h",b"\x1b[?7l",b"\x1bM",b"\x1bD",b"\x1bE"
 ];
 let mut normalized=0;
 for i in 0..100000{
  let variant=next(&mut rng)%100;
  let mut seq=None;
  if variant<80{for _ in 0..=next(&mut rng)%20 {let action=sequences[next(&mut rng)%sequences.len()];seq=Some(action);parser.advance(&mut term,action); if term.grid().display_offset()>term.history_size(){normalized+=1;term.scroll_display(Scroll::Bottom);}}}
  else if variant<88{let step=(next(&mut rng)%10) as i32-5;term.scroll_display(Scroll::Delta(step));}
  else if variant<92{let cols=2+next(&mut rng)%60;let rows=1+next(&mut rng)%20;term.resize(Grid::new(cols,rows));}
  else if variant<95{base.foreground=[(next(&mut rng)%255) as u8,34,56];base.background=[12,34,(next(&mut rng)%255) as u8];}
  else if variant<97{term.scroll_display(Scroll::Bottom);}
  else if variant==97{term.set_options(Config{scrolling_history:next(&mut rng)%100,..Default::default()});}
  if term.grid().display_offset()>term.history_size(){normalized+=1;term.scroll_display(Scroll::Bottom);}
  let expected=std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| baseline::snapshot(&term,base))).unwrap_or_else(|_|panic!("baseline failed iteration {i} variant={variant} seq={seq:?} size={}x{} offset={} hist={}",term.columns(),term.screen_lines(),term.grid().display_offset(),term.history_size()));
  let got=frames.snapshot(&mut term,base);
  assert_eq!(got,expected,"iteration={i} variant={variant} seq={seq:?}");
  if i%17==0{let same=frames.snapshot(&mut term,base);assert_eq!(same,expected);}
 }
 eprintln!("normalized invalid upstream offset states: {normalized}");
}
fn main(){}
