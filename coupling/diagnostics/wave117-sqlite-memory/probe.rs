
#[cfg(test)]
mod w117_oracle {
    use super::*;
    use memory_adapter::MemoryStore as _;
    use serde_json::json;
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
            if ACTIVE.load(Relaxed) {
                ALLOC.fetch_add(1,Relaxed);BYTES.fetch_add(layout.size(),Relaxed);
            }
            unsafe {System.alloc(layout)}
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout){unsafe{System.dealloc(ptr,layout)}}
    }
    fn setup()->Mutex<Connection> {
        let conn=Connection::open_in_memory().unwrap();
        conn.execute_batch(SCHEMA).unwrap();
        Mutex::new(conn)
    }
    fn measure<T>(work:impl FnOnce()->T)->(T,usize,usize){
        ALLOC.store(0,Relaxed);BYTES.store(0,Relaxed);ACTIVE.store(true,Relaxed);
        let out=work();ACTIVE.store(false,Relaxed);
        (out,ALLOC.load(Relaxed),BYTES.load(Relaxed))
    }
    fn db_metadata(conn:&Mutex<Connection>)->String {
        conn.lock().unwrap().query_row("SELECT metadata FROM memory_items", [], |row| row.get(0)).unwrap()
    }

    #[test]
    fn nested_label_rows_keep_canonical_sqlite_bytes_depth_errors_and_result_order() {
        let output=PathBuf::from(std::env::var_os("W117_OUTPUT").unwrap());
        std::fs::create_dir_all(&output).unwrap();
        let labels=serde_json::from_str::<Value>(r#"{"z":{"notes":["é","🦀\n\u0000",false],"a":null},"tag":[[["строка"]]],"a":true}"#).unwrap();
        let deep_enough=json!([[[[[["х"]]]]]]);
        let numerical=serde_json::from_str::<Value>(r#"{"z":[-0.0,1.2345678901234567,18446744073709551615],"a":{"v":"ёж"}}"#).unwrap();
        for (name,meta) in [
            ("nested",labels),("nested-array",json!([["тест","plain"],{"y":true,"x":null}])),
            ("depth-fallback",deep_enough),("numbers",numerical),
        ] {
            let store=SqliteMemoryStore{conn:setup()};
            let reference=setup();
            let body=format!("needle {}\n\t\0 {}",name,"данные".repeat(7000));
            let item=MemoryItem::new("факт",body,meta);
            let (written,wa,wb)=measure(||store.remember(&item));
            written.unwrap();
            remember_impl(&reference, &serde_json::to_string(&item).unwrap()).unwrap();
            let stored_metadata=db_metadata(&store.conn);
            assert_eq!(stored_metadata,db_metadata(&reference));
            std::fs::write(output.join(format!("{name}.metadata")),stored_metadata).unwrap();
            for (mode,query) in [("all",MemoryQuery::new("",5)),("fts",MemoryQuery::new("needle",5))] {
                let expected=serde_json::from_str::<Vec<MemoryItem>>(&serde_json::to_string(&recall_rows(&reference,&query).unwrap()).unwrap()).unwrap();
                let (recalled,ra,rb)=measure(||store.recall(&query));
                let actual=recalled.unwrap();
                assert_eq!(actual,expected);
                let wire=serde_json::to_vec(&actual).unwrap();
                assert_eq!(wire,serde_json::to_vec(&expected).unwrap());
                std::fs::write(output.join(format!("{name}.{mode}.json")),wire).unwrap();
                println!("{name}/{mode} write_alloc={wa} write_bytes={wb} recall_alloc={ra} recall_bytes={rb}");
            }
        }
        let store=SqliteMemoryStore{conn:setup()};
        let query=MemoryQuery::new("needle",1);
        for n in [125,126] {
            let metadata=format!("{}null{}","[".repeat(n),"]".repeat(n));
            store.conn.lock().unwrap().execute("INSERT INTO memory_items(kind,content,metadata,created_at) VALUES ('fact','needle',?1,0)",[&metadata]).unwrap();
            let legacy_rows=recall_rows(&store.conn,&query).unwrap();
            let expected=serde_json::from_str::<Vec<MemoryItem>>(&serde_json::to_string(&legacy_rows).unwrap());
            let actual=store.recall(&query);
            match expected {
                Ok(expected)=>assert_eq!(actual.unwrap(),expected),
                Err(error)=>assert_eq!(actual.unwrap_err().message,error.to_string())
            }
            store.conn.lock().unwrap().execute("DELETE FROM memory_items",[]).unwrap();
        }
        let meta=(0..150).fold(Value::Null,|v,_|json!([v]));
        let too_deep=MemoryItem::new("fact","needle",meta);
        let expected=remember_impl(&setup(),&serde_json::to_string(&too_deep).unwrap()).unwrap_err();
        assert_eq!(store.remember(&too_deep).unwrap_err().message,format!("{expected:#}"));
        assert_eq!(store.conn.lock().unwrap().query_row("SELECT count(*) FROM memory_items",[],|row|row.get::<_,i64>(0)).unwrap(),0);
    }
}
