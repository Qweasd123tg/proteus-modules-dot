#![allow(dead_code)]
mod graph;
mod inline_list;
fn main() {
    let data=std::fs::read_to_string("w-lane-width-witness/git-log.bin").unwrap();
    let fields=data.trim_end_matches('\0').split('\0').collect::<Vec<_>>();
    let rows=graph::layout(fields.chunks_exact(2).map(|p|(p[0],p[1].split_ascii_whitespace())));
    let widths:Vec<_>=rows.iter().map(|r|r.up().iter().chain(r.down()).flat_map(|s|[s.from,s.to]).fold(r.lane,u8::max) as usize+1).collect();
    let first=widths.iter().position(|&w|w==graph::LANES).unwrap();
    let total:usize=rows.iter().map(|r|r.up().len()+r.down().len()).sum();
    let skipped:usize=rows[first+1..].iter().map(|r|r.up().len()+r.down().len()).sum();
    assert_eq!(widths.iter().copied().max(),Some(64));
    println!("actual git --date-order --branches 64 branches x50 commits, rows={}, first max at {first}, total segments {total}, skipped {skipped}",rows.len());
}
