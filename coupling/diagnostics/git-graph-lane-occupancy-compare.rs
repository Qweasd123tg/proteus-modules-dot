#[path = "before.rs"]
mod a;
#[path = "after.rs"]
mod b;
fn same(nodes: &[Vec<usize>]) {
    let ids: Vec<String> = (0..nodes.len() + 3).map(|i| i.to_string()).collect();
    let data = || {
        nodes
            .iter()
            .enumerate()
            .map(|(i, ps)| (ids[i].as_str(), ps.iter().map(|j| ids[*j].as_str())))
    };
    let x = a::layout(data());
    let y = b::layout(data());
    assert_eq!(x.len(), y.len());
    for (l, r) in x.iter().zip(y.iter()) {
        assert_eq!((l.lane, l.color), (r.lane, r.color));
        for (ll, rr) in [(&l.up, &r.up), (&l.down, &r.down)] {
            assert!(
                ll.iter()
                    .map(|s| (s.from, s.to, s.color))
                    .eq(rr.iter().map(|s| (s.from, s.to, s.color)))
            );
        }
    }
}
fn num(seed: &mut u64) -> usize {
    *seed = seed
        .wrapping_mul(6364136223846793005)
        .wrapping_add(1442695040888963407);
    (*seed >> 32) as usize
}
fn main() {
    same(&[]);
    for seed in 0..3072 {
        let mut s = seed + 44;
        let n = 1 + num(&mut s) % 64;
        let mut nodes = vec![vec![]; n];
        for (i, parents) in nodes.iter_mut().enumerate() {
            let count = num(&mut s) % 5;
            for _ in 0..count {
                parents.push(i + 1 + num(&mut s) % (n + 2 - i));
            }
        }
        same(&nodes);
    }
    let mut wide = vec![vec![]; 131];
    wide[0] = (1..=130).collect();
    same(&wide);
    let mut long = vec![vec![]; 1027];
    long[0] = vec![1025, 1026];
    long[1025] = vec![1026];
    same(&long);
    println!("3072 deterministic random DAGs + empty, 130-parent merge, 1027-row late crossing");
}
