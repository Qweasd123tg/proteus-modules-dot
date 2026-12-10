
#[cfg(test)]
mod w116_oracle {
    use super::*;
    use std::alloc::{GlobalAlloc,Layout,System};
    use std::sync::atomic::{AtomicBool,AtomicUsize,Ordering::Relaxed};
    struct CountAlloc;
    #[global_allocator]
    static GLOBAL:CountAlloc=CountAlloc;
    static ACTIVE:AtomicBool=AtomicBool::new(false);
    static ALLOC:AtomicUsize=AtomicUsize::new(0);
    static BYTES:AtomicUsize=AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            if ACTIVE.load(Relaxed){ALLOC.fetch_add(1,Relaxed);BYTES.fetch_add(layout.size(),Relaxed);}
            unsafe {System.alloc(layout)}
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout){unsafe{System.dealloc(ptr,layout)}}
    }

    #[test]
    fn filtered_memory_rows_borrow_text_without_changing_match_or_error_parity() {
        let dir=tempfile::tempdir().unwrap();
        let file=dir.path().join("memory.jsonl");
        let mut n=0;
        let deep=format!(r#"{{"kind":"kind","content":"miss","metadata":{}null{}}}"#,"[".repeat(150),"]".repeat(150));
        for raw in [
            r#"{"kind":"fact","content":"needle","metadata":{"a":{"b":"é"}}}"#,
            r#"{"content":"quote \"needle\"","kind":"escaped","metadata":[null,false,2]}"#,
            r#"{"kind":"\u00e9","content":"\u006eeedle","metadata":null,"unknown":42}"#,
            r#"{"kind":"fact","content":"x","metadata":{"key":1,"key":2}}"#,
            r#"["fact","needle",null]"#,
            r#"{"kind":"fact","content":"x","metadata":1e9999}"#,
            r#"{"kind":1,"content":"x","metadata":null}"#,
            r#"{"kind":"fact","content":false,"metadata":null}"#,
            r#"{"kind":"fact","content":"x"}"#,
            r#"{"kind":"fact","kind":"duplicate","content":"x","metadata":{}}"#,
            r#"{"kind":"fact","content":"x","metadata":null,"metadata":false}"#,
            r#"{"kind":"fact","content":"\uD800","metadata":null}"#,
            r#"{"kind":"fact","content":"x","metadata":{"broken":}}"#,
            &deep,
            r#"["fact","needle",null,12]"#,
            r#"{"kind":"fact","content":"x","metadata":null} {}"#,
            "null",
        ] {
            fs::write(&file,format!("{raw}\r\n")).unwrap();
            for query in ["needle","","é"] {
                let requested=MemoryQuery::new(query,8);
                let actual=recall_impl(&file,&requested);
                match serde_json::from_str::<MemoryItem>(raw){
                    Ok(stock)=> {
                        let expected=(query.is_empty()||stock.content.contains(query)).then_some(stock).into_iter().collect::<Vec<_>>();
                        let actual=actual.unwrap();
                        assert_eq!(serde_json::to_vec(&actual).unwrap(),serde_json::to_vec(&expected).unwrap());
                    },
                    Err(stock)=> {
                        let error=actual.unwrap_err();
                        assert_eq!(error.chain().last().unwrap().to_string(),stock.to_string(),"{raw}");
                    },
                }
                n+=1;
            }
        }
        let ordinary=MemoryItem::new("fact","x".repeat(4096),serde_json::json!({"kind":"test"}));
        let hit=MemoryItem::new("fact","именно needle 🌲",serde_json::json!([null,1,2]));
        for misses in [0,32,512] {
            let mut raw=format!("{}\n",serde_json::to_string(&ordinary).unwrap()).repeat(misses).into_bytes();
            raw.extend(serde_json::to_vec(&hit).unwrap());
            raw.extend(b"\ninvalid after a full result\n");
            fs::write(&file,&raw).unwrap();
            let query=MemoryQuery::new("needle",1);
            ALLOC.store(0,Relaxed); BYTES.store(0,Relaxed);ACTIVE.store(true,Relaxed);
            let actual=recall_impl(&file,&query);
            ACTIVE.store(false,Relaxed);
            let actual=actual.unwrap();
            assert_eq!(actual,[hit.clone()]);
            assert_eq!(fs::read(&file).unwrap(),raw);
            println!("misses={misses} alloc={} bytes={} parity_checks={n} exact_hit=true",ALLOC.load(Relaxed),BYTES.load(Relaxed));
        }
    }
}
