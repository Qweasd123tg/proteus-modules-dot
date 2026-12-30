    #[test]
    #[ignore]
    fn bench_clean_layout_phase() {
        use std::hint::black_box;
        for (width, dirty, loops) in [(8192,false,300),(512,false,1200),(64,false,5000),(512,true,1200)] {
            let listing = tree::Listing::parse(&json!({"workspace_path":"/work/proj","entries":
                (0..width).map(|i|json!({"name":format!("f{i}"),"path":format!("f{i}"),"kind":"file"})).collect::<Vec<_>>()
            }));
            let mut files=Files::default();
            let mut host=Host::default();
            if dirty {
                files.git.apply_snapshot(&json!({"repository":true,"entries":[{"path":"f1","status":"modified"}]}));
            }
            for _ in 0..2 {
                let inputs=files.panel_inputs(&host,"left",&mut |_:&str|Ok(listing.clone())).unwrap();
                files.panel_root("left",inputs,false);
            }
            let mut no_fetch=|_:&str|panic!("unexpected listing");
            let cached=files.panel_inputs(&host,"left",&mut no_fetch).unwrap();
            files.clean_layout=None;
            let complete=files.panel_inputs(&host,"left",&mut no_fetch).unwrap();
            assert!(cached==complete);
            let phases = |files: &mut Files, host: &mut Host, old:bool| {
                let begin=Instant::now();
                for i in 0..loops {
                    if old { files.clean_layout=None; }
                    host.active_document=Some(json!(if i%2==0 {"f1"} else {"f2"}));
                    black_box(files.panel_inputs(host,"left",&mut no_fetch).unwrap());
                }
                begin.elapsed().as_nanos() as f64 / loops as f64
            };
            let mut phases=phases;
            for i in 0..7 {
                let (before,after)=if i%2==0 {
                    (phases(&mut files,&mut host,true),phases(&mut files,&mut host,false))
                } else {
                    let after=phases(&mut files,&mut host,false);
                    (phases(&mut files,&mut host,true),after)
                };
                eprintln!("width {width} dirty {dirty} pair {i} {before:.2} {after:.2}");
            }
        }
    }

