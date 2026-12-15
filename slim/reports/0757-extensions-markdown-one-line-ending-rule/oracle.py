"""Compile the exact boundary functions with a deterministic source matrix.

The only stub is an mdast node carrying supplied positions for prose_break.
wire.py separately exercises the real parser and native stdio worker.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HEADER = """
use std::ops::Range;
mod markdown {
    pub mod mdast {
        pub struct Point { pub offset:usize }
        pub struct Position { pub start:Point, pub end:Point }
        pub enum Node {
            Paragraph(Position), Heading(Position), Other(Position)
        }
        impl Node {
            pub fn position(&self)->Option<&Position> {
                match self { Self::Paragraph(p)|Self::Heading(p)|Self::Other(p)=>Some(p) }
            }
        }
    }
}
"""

MATRIX = r'''
use markdown::mdast::{Node, Position, Point};

fn walk(buf: &mut String, depth: usize, alphabet: &[&str], check: &mut impl FnMut(&str)) {
    check(buf);
    if depth == 0 { return; }
    let keep=buf.len();
    for fragment in alphabet {
        buf.push_str(fragment);
        walk(buf,depth-1,alphabet,check);
        buf.truncate(keep);
    }
}

fn position(start:usize,end:usize)->Position {
    Position { start:Point{offset:start}, end:Point{offset:end} }
}

fn main() {
    const ATOMS:[&str;8]=["A","Ж","\r","\n"," ","\t","\u{a0}","\r\n"];
    let mut blanks:usize=0;
    walk(&mut String::new(),6,&ATOMS,&mut |text| {
        assert_eq!(old::blank(text),new::blank(text),"blank {text:?}");
        blanks+=1;
    });
    let mut prose:usize=0;
    walk(&mut String::new(),4,&ATOMS,&mut |middle| {
        let text=format!("Я{middle}After");
        let end="Я".len();
        let start=end+middle.len();
        for previous in [Node::Paragraph(position(0,end)),Node::Heading(position(0,end))] {
            for next in [Node::Paragraph(position(start,text.len())),
                         Node::Heading(position(start,text.len())),
                         Node::Other(position(start,text.len()))] {
                assert_eq!(old::prose(&text,&previous,&next),new::prose(&text,&previous,&next),
                           "prose {text:?}");
                prose+=1;
            }
        }
    });
    let eols=["\n","\r","\r\n","\r\r\n","\n\r","\r\n\n",""];
    let mut fences=0;
    let ticks=char::from(96).to_string();
    let opening=[ticks.repeat(3)+"mermaid","$$".into(),"~~~json".into(),
                 "    ".to_owned()+&ticks.repeat(3),ticks.repeat(3),
                 ticks.repeat(2),"x".into()];
    let closing=[ticks.repeat(3),"~~".into(),"~~~".into(),"$$".into(),
                 ticks.repeat(4),ticks.repeat(3)+"x",ticks.repeat(3)+"\u{a0}",
                 "   ".to_owned()+&ticks.repeat(3)+" \t",ticks.repeat(2),
                 "    ".to_owned()+&ticks.repeat(3),String::new()];
    for open in &opening {
        for eol in eols {
            for content in ["","λ🧭","line\rnext","same\nline","\u{a0}","    X"] {
                for separator in eols {
                    for close in &closing {
                        for suffix in ["","\r","\r\n"] {
                            let s=format!("{open}{eol}{content}{separator}{close}{suffix}");
                            assert_eq!(old::fence(&s),new::fence(&s),"fence {s:?}");
                            fences+=1;
                        }
                    }
                }
            }
        }
    }
    println!("blank={blanks} prose={prose} fences={fences} comparisons={}",blanks+prose+fences);
}
'''

def block(text, name):
    start=text.index(f"fn {name}(")
    first=text.index("{",start)
    depth=0
    for index in range(first,len(text)):
        char=text[index]
        depth+=(char=="{")-(char=="}")
        if not depth:
            return text[start:index+1]
    raise ValueError(name)

def module(name, source):
    names=["has_blank_line","prose_break","is_prose","closed_source"]
    pre=""
    if "fn after_line_ending(" in source:
        pre=next(line for line in source.splitlines() if line.startswith("const LINE_ENDINGS:"))
        names=["after_line_ending","after_next_line_ending"]+names
    return (f"mod {name} {{ use super::{{markdown,Range}};\n"+pre+"\n"+
            "\n".join(block(source,n) for n in names)+"""
    pub(super) fn blank(text:&str)->bool { has_blank_line(text) }
    pub(super) fn prose(t:&str,a:&markdown::mdast::Node,b:&markdown::mdast::Node)->Option<usize> {
        prose_break(t,a,b)
    }
    pub(super) fn fence(text:&str)->Option<Range<usize>> { closed_source(text) }
    }
    """)

def run(args, before, after, temp):
    src,exe=temp/"eol.rs",temp/"eol"
    src.write_text(HEADER+module("old",before)+module("new",after)+MATRIX)
    subprocess.run([os.environ.get("RUSTC","rustc"),"--edition=2024","-Copt-level=2",
                    "-Cstrip=debuginfo",str(src),"-o",str(exe)],check=True)
    return subprocess.run([exe],capture_output=True,text=True,timeout=15)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("before",type=Path)
    ap.add_argument("after",type=Path)
    args=ap.parse_args()
    before,after=args.before.read_text(),args.after.read_text()
    mutations=[
      ("split-CRLF-into-two",r'text.strip_prefix("\r\n")',r"text.strip_prefix('\r')","blank"),
      ("treat-NBSP-like-indent",r".trim_start_matches([' ', '\t'])"+ "\n            .starts_with(LINE_ENDINGS)",
       r".trim_start_matches([' ', '\t', '\u{a0}'])"+ "\n            .starts_with(LINE_ENDINGS)","blank"),
      ("shift-payload-by-one","raw.len() - after_next_line_ending(raw)?.len()",
       "raw.len() - after_next_line_ending(raw)?.len() + 1","fence"),
      ("forget-prose-CRLF","after_line_ending(between)?","between.strip_prefix(LINE_ENDINGS)?","prose"),
      ("accept-NBSP-after-closer","raw.trim_end_matches(LINE_ENDINGS)","raw.trim_end()","fence"),
    ]
    with tempfile.TemporaryDirectory(prefix="markdown-eol-oracle-") as t:
        result=run(args,before,after,Path(t))
        assert result.returncode==0,result.stderr
        print(result.stdout.strip(),flush=True)
        for name,old,new,phase in mutations:
            assert after.count(old)==1,(name,old)
            result=run(args,before,after.replace(old,new),Path(t))
            # A mutation must be caught by the differential, not fail to compile.
            assert result.returncode!=0 and "assertion" in result.stderr and phase in result.stderr,(name,result.stderr)
            print("caught",name,"in",phase,flush=True)

if __name__=="__main__":
    main()
