extern crate proteus_diff;
use std::sync::Arc;
use std::time::Instant;
fn anon() -> u64 {
    let text=std::fs::read_to_string("/proc/self/smaps_rollup").unwrap();
    text.lines().find_map(|l|l.strip_prefix("Pss_Anon:").map(|r|r.split_whitespace().next().unwrap().parse().unwrap())).unwrap()
}
fn data(n:usize, lines:usize)->Vec<String>{
    (0..n).map(|i|{
        let mut p=format!("*** Begin Patch\n*** Add File: output-{i}.rs\n");
        use std::fmt::Write;
        for row in 0..lines {
            writeln!(&mut p,"+let value_{row:05} = \"synthetic deterministic patch body {i:04}\";").unwrap();
        }
        p.push_str("*** End Patch\n");
        p
    }).collect()
}
fn prepare(patches:&[String], count:usize)->Vec<Vec<Arc<proteus_diff::File>>>{
    patches[..count].iter().map(|p|proteus_diff::parse(p,&[]).into_iter().map(Arc::new).collect()).collect()
}
fn main(){
    let mut args=std::env::args().skip(1);
    let mode=args.next().unwrap();
    let n:usize=args.next().unwrap().parse().unwrap();
    let mounted:usize=args.next().unwrap().parse().unwrap();
    let lines:usize=args.next().unwrap().parse().unwrap();
    let patches=data(n,lines);
    let before=anon();
    if mode=="verify"{
        let eager=prepare(&patches,n); let demand=prepare(&patches,mounted);
        assert_eq!(&eager[..mounted],&demand[..]);
        assert_eq!(eager.len(),n);
        assert!(demand.iter().all(|f|f.len()==1 && f[0].lines.len()==lines));
        println!("exact parsed files match: {mounted}/{n}");
        return
    }
    let count=if mode=="old" {n} else {mounted};
    let t=Instant::now();
    let parsed=prepare(&patches,count);
    let elapsed=t.elapsed().as_nanos();
    std::hint::black_box(&parsed);
    let after=anon();
    println!("{mode},{n},{mounted},{lines},{},{count},{elapsed},{before},{after},{}",
        patches.iter().map(String::len).sum::<usize>(),
        parsed.iter().map(|p|p[0].lines.len()).sum::<usize>());
}
