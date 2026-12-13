// Stand-only. Append to packages/files/src/tree_tests.rs in each temporary copy.
#[test]
fn arch61_folder_lifetime_trace() {
    fn frame(p: &mut Project, mut read: impl FnMut(&str) -> Result<Listing>) -> Value {
        let mut calls = Vec::new();
        let mut lines = Vec::new();
        let result = p.visit_lines(
            |_| "demo".to_owned(),
            &mut |path| {
                calls.push(path.to_owned());
                read(path)
            },
            |row| {
                lines.push(json!([
                    row.id(),
                    row.path(),
                    row.label(),
                    row.depth,
                    row.kind.expanded()
                ]))
            },
        );
        let mut open: Vec<_> = p.expanded.iter().collect();
        open.sort_unstable();
        let mut chains: Vec<_> = p.opening_chains.iter().collect();
        chains.sort_unstable();
        let observed: Vec<_> = [
            "a",
            "a/β",
            "a/β/old",
            "a/β/new",
            "peer/leaf",
            "pin/selected",
        ]
        .into_iter()
        .map(|path| (path, p.exists(path), format!("{:?}", p.kind(path))))
        .collect();
        json!({
            "reads": calls, "rows": lines, "open": open, "chains":chains, "observed": observed,
            "result":result.map_err(|err| err.to_string()), "expanding": p.expanding_subtree,
        })
    }

    let initial = workspace(&[
        ("", &[("a", true), ("peer", true), ("pin", true)]),
        ("a", &[("β", true)]),
        ("a/β", &[("old", false)]),
        ("peer", &[("leaf", false)]),
        ("pin", &[("selected", false)]),
    ]);
    let mut changed = initial.clone();
    changed.insert(
        "a/β".into(),
        workspace(&[("a/β", &[("new", false)])])
            .remove("a/β")
            .unwrap(),
    );
    for full in [false, true] {
        for park in [false, true] {
            for (target, child) in [("", "a"), ("a", "a/β"), ("a/β", "a/β/old")] {
                for answer in ["pending", "failed", "partial", "empty", "changed"] {
                    let mut p = Project::default();
                    let mut records = vec![];
                    p.reveal("a/β/old");
                    records.push(frame(&mut p, loader(&initial)));
                    assert_eq!(p.kind("a/β/old"), Some(Kind::File));
                    if park {
                        p.release_idle_listings(Some("pin/selected"));
                        assert_eq!(p.kind("peer/leaf"), None);
                        assert_eq!(p.kind("pin/selected"), Some(Kind::File));
                    }
                    let warm = frame(&mut p, |path| panic!("unexpected reread {path}"));
                    assert_eq!(warm["rows"], records[0]["rows"]);
                    records.push(warm);
                    p.invalidate(full);
                    let arrival = frame(&mut p, |path| {
                        if path == target {
                            match answer {
                                "pending" => return Err(proteus_extension::HttpPending.into()),
                                "failed" => {
                                    return Err(proteus_extension::anyhow!("fixture unavailable"));
                                }
                                "partial" => {
                                    return Ok(Listing {
                                        truncated: true,
                                        ..Listing::default()
                                    });
                                }
                                "empty" => return Ok(Listing::default()),
                                _ => {}
                            }
                        }
                        let data = if answer == "changed" {
                            &changed
                        } else {
                            &initial
                        };
                        loader(data)(path)
                    });
                    assert_eq!(
                        arrival["reads"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .filter(|v| v.as_str() == Some(target))
                            .count(),
                        1
                    );
                    match answer {
                        "pending" => {
                            assert_eq!(p.kind("a/β/old"), Some(Kind::File));
                            assert_eq!(arrival["rows"], records[0]["rows"]);
                        }
                        "failed" => {
                            assert_eq!(p.kind("a/β/old"), None);
                            assert!(p.exists(child));
                            assert_eq!(arrival["result"].get("Err").is_some(), target.is_empty());
                        }
                        "partial" => assert!(p.exists(child)),
                        "empty" => assert!(!p.exists(child)),
                        _ => {
                            assert!(!p.exists("a/β/old"));
                            assert_eq!(p.kind("a/β/new"), Some(Kind::File));
                        }
                    }
                    records.push(arrival);
                    let retry = frame(&mut p, loader(&initial));
                    if answer == "failed" || answer == "pending" {
                        let fetched = retry["reads"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .any(|v| v.as_str() == Some(target));
                        assert_eq!(fetched, target.is_empty() || answer == "pending");
                    }
                    records.push(retry);
                    // Roll back to the old rows and revalidate the real owner, then drop the cache.
                    p.invalidate(true);
                    p.reveal("a/β/old");
                    records.push(frame(&mut p, loader(&initial)));
                    assert_eq!(p.kind("a/β/old"), Some(Kind::File));
                    p.clear_listings();
                    assert!(p.exists("a/β/old") && p.kind("a/β/old").is_none());
                    records.push(frame(&mut p, loader(&initial)));
                    assert_eq!(records.last().unwrap()["rows"], records[0]["rows"]);
                    eprintln!("CASE {}", json!([full, park, target, answer, records]));
                }
            }
        }
    }

    // A parked directory is not a cached error. Opening it must drive background
    // completion; closing it early must not resurrect the expansion.
    for collapse in [false, true] {
        for recursive in [false, true] {
            let mut p = Project::default();
            let mut records = vec![frame(&mut p, loader(&initial))];
            p.release_idle_listings(None);
            assert_eq!(p.kind("peer/leaf"), None);
            let mut starts = Vec::new();
            let mut unavailable = |path: &str| {
                starts.push(path.to_owned());
                Err(proteus_extension::HttpPending.into())
            };
            if recursive {
                p.expand_all("peer", &mut unavailable);
            } else {
                p.expand("peer", &mut unavailable);
            }
            assert_eq!(starts, ["peer"]);
            assert!(p.is_expanded("peer"));
            let pending = frame(&mut p, |path| {
                assert_eq!(path, "peer");
                Err(proteus_extension::HttpPending.into())
            });
            assert_eq!(pending["reads"], json!(["peer"]));
            records.push(pending);
            if collapse {
                p.collapse("peer");
            }
            let mut resumed = Vec::new();
            p.continue_expansion(&mut |path| {
                resumed.push(path.to_owned());
                loader(&initial)(path)
            });
            assert_eq!(resumed.len(), usize::from(!collapse && recursive));
            let live = frame(&mut p, loader(&initial));
            assert_eq!(
                live["reads"].as_array().unwrap().len(),
                usize::from(!collapse && !recursive)
            );
            assert_eq!(p.is_expanded("peer"), !collapse);
            assert_eq!(p.kind("peer/leaf").is_some(), !collapse);
            records.push(live);
            eprintln!(
                "CASE {}",
                json!([collapse, recursive, starts, resumed, records])
            );
        }
    }

    // An unresolved expanded folder has priority over every collapsed sibling.
    // Once only collapsed folders remain stale, speculative reads keep their cap.
    let mut names: Vec<String> = (0..LOOKAHEAD + 6).map(|i| format!("cold-{i:03}")).collect();
    names.push("opened".into());
    let root = Listing {
        entries: names
            .iter()
            .map(|path| Entry::new(Cow::Borrowed(path.as_str()), path.clone(), Kind::Directory))
            .collect(),
        ..Listing::default()
    };
    let available = |path: &str| -> Result<Listing> {
        if path.is_empty() {
            return Ok(root.clone());
        }
        Ok(Listing {
            entries: Box::new([Entry::new(
                Cow::Borrowed("leaf"),
                format!("{path}/leaf"),
                Kind::File,
            )]),
            ..Listing::default()
        })
    };
    let mut p = Project::default();
    p.reveal("opened/leaf");
    let mut phases = Vec::new();
    let first = frame(&mut p, available);
    assert_eq!(first["reads"][0], "");
    assert_eq!(first["reads"][1], "opened");
    assert_eq!(first["reads"].as_array().unwrap().len(), 2 + LOOKAHEAD);
    phases.push(first);
    let tail = frame(&mut p, available);
    assert_eq!(tail["reads"].as_array().unwrap().len(), 6);
    phases.push(tail);
    p.invalidate(true);
    let busy = frame(&mut p, |path| {
        if path == "opened" {
            Err(proteus_extension::HttpPending.into())
        } else {
            available(path)
        }
    });
    assert_eq!(busy["reads"], json!(["", "opened"]));
    phases.push(busy);
    let waiting = frame(&mut p, |path| {
        if path == "opened" {
            available(path)
        } else {
            Err(proteus_extension::HttpPending.into())
        }
    });
    assert_eq!(waiting["reads"][0], "opened");
    assert_eq!(waiting["reads"].as_array().unwrap().len(), 1 + LOOKAHEAD);
    phases.push(waiting);
    let resume = frame(&mut p, available);
    assert_eq!(resume["reads"].as_array().unwrap().len(), LOOKAHEAD);
    phases.push(resume);
    let final_six = frame(&mut p, available);
    assert_eq!(final_six["reads"].as_array().unwrap().len(), 6);
    phases.push(final_six);
    p.release_idle_listings(None);
    p.invalidate(false);
    let after_park = frame(&mut p, available);
    assert_eq!(after_park["reads"], json!(["", "opened"]));
    phases.push(after_park);
    eprintln!("CASE {}", json!(["wide", phases]));
}
