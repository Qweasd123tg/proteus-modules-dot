mod old;
mod new;

fn check(values: &[String]) {
    assert_eq!(
        format!("{:?}", old::parse_inspect_plan_command(values)),
        format!("{:?}", new::parse_inspect_plan_command(values)),
        "{values:?}"
    );
    assert_eq!(
        format!("{:?}", old::parse_inspect_topology_command(values)),
        format!("{:?}", new::parse_inspect_topology_command(values)),
        "{values:?}"
    );
}

fn main() {
    let atoms = [
        "--format", "--format=", "--format=json", "--format=md", "--format=path",
        "--format=runtime_mmd", "--format=mmd", "--format=table", "--format=text",
        "--format=bogus", "json", "text", "md", "map", "", "--unknown",
    ];
    let mut count = 0;
    for head in [vec![], vec!["inspect"], vec!["inspect", "plan"], vec!["inspect", "topology"], vec!["inspect", "other"], vec!["doctor"]] {
        let seed: Vec<String> = head.iter().map(|s| s.to_string()).collect();
        let mut level = vec![seed];
        for _ in 0..=3 {
            for values in &level {
                check(values);
                count += 1;
            }
            level = level.into_iter().flat_map(|values| atoms.map(|atom| {
                let mut copy = values.clone();
                copy.push(atom.to_owned());
                copy
            })).collect();
        }
    }
    println!("{count} CLI argument lists produced identical parser values and errors");
}
