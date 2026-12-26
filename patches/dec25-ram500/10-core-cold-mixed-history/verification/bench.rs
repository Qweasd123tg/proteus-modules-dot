fn bench() {
    use std::io::{BufRead,BufReader,BufWriter,Write};
    use std::fs::File;
    use crate::core::{HistoryMutated,JOURNAL_SCHEMA_VERSION,MixedRow};
    use crate::domain::{new_record_id,new_session_id,HostedToolActivity,HostedToolStatus,WebSearchAction};
    use crate::model_standard::{CanonicalMessage,MessageRole};
    let args=std::env::args().collect::<Vec<_>>();
    let path=&args[2];
    if args[1]=="generate" {
        let mut writer=BufWriter::new(File::create(path).unwrap());
        let session_id=new_session_id();
        let rows=args[3].parse::<usize>().unwrap();
        let n=args[4].parse::<usize>().unwrap();
        for i in 0..rows {
            let data=format!("entry {i} {}","abcd".repeat(n/4));
            let messages=vec![
                CanonicalMessage::text(MessageRole::User,data),
                CanonicalMessage::text(MessageRole::Assistant,"small reply"),
                CanonicalMessage::new(MessageRole::Assistant,vec![ContentPart::HostedToolActivity{activity:HostedToolActivity::WebSearch{id:format!("search{i}"),status:HostedToolStatus::Completed,action:WebSearchAction::Search{queries:vec![],sources:vec![]}}}])
            ];
            let rec=JournalRecord{schema_version:JOURNAL_SCHEMA_VERSION,record_id:new_record_id(),session_seq:i as u64+1,timestamp_ms:i as i64,session_id,execution_id:None,thread_id:None,turn_id:None,entry:JournalEntry::HistoryMutated(HistoryMutated{previous_revision:i as u64,new_revision:i as u64+1,mutation:HistoryMutationKind::Append,messages,compaction:None,tool_results:vec![]})};
            serde_json::to_writer(&mut writer,&rec).unwrap();writer.write_all(b"\n").unwrap();
        }
        return;
    }
    let each=|visit:&mut dyn FnMut(JournalRecord)->Result<()>|->Result<()> {
        let mut file=BufReader::with_capacity(64*1024,File::open(path)?);let mut buf=Vec::new();
        loop {buf.clear();if file.read_until(b'\n',&mut buf)?==0{break;}visit(serde_json::from_slice(&buf)?)?;} Ok(())
    };
    let mut history=Vec::new();
    each(&mut |record|{if let JournalEntry::HistoryMutated(m)=record.entry{history.extend(m.messages);} Ok(())}).unwrap();
    let read=||{std::fs::read_to_string("/proc/self/smaps_rollup").unwrap().lines().find(|l|l.starts_with("Pss_Anon:")).unwrap().split_whitespace().nth(1).unwrap().parse::<u64>().unwrap()};
    let start=read();
    let mode=&args[1];
    let now=std::time::Instant::now();
    let mut source=crate::core::JournalReadSnapshot(path.into());
    let rows = if mode=="base" {
        journal_transcript_for_startup(&mut source,&[],&mut |_,_|{}, &[]).unwrap()
    } else {journal_transcript_for_startup(&mut source,&[],&mut |_,_|{},&history).unwrap()};
    let ms=now.elapsed().as_secs_f64()*1e3;
    let anon=read(); let mut wire=std::fs::File::create(&args[3]).unwrap();
    let (n,shared,rowb)=match &rows {
        DisplayRows::Full(rows)=>{serde_json::to_writer(&mut wire,&rows).unwrap();(rows.len(),0,std::mem::size_of::<AppTranscriptMessage>())}
        DisplayRows::Mixed(rows)=>{serde_json::to_writer(&mut wire,&rows).unwrap();(rows.len(),rows.iter().filter(|r|matches!(r,MixedRow::Shared(_))).count(),std::mem::size_of::<MixedRow>())}
        DisplayRows::Text(_)=>unreachable!(),
    };
    println!("{} {} {:.2} {} {} {} {}",mode,n,ms,start,anon,shared,rowb);
    std::hint::black_box(history);
}
