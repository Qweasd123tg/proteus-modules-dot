use std::{cell::Cell, rc::Rc};
use opentui::{testing::TestApp, widget::{Container, Markdown}};
fn app(hook: bool, width: u16, height: u16) -> (TestApp, Markdown, Rc<Cell<usize>>, Rc<Cell<usize>>) {
    let app=TestApp::with_hyperlinks(width,height);
    app.set_verify(false);
    let doc=Markdown::new(&app).streaming(true);
    let cells=Rc::new(Cell::new(0));
    let prose=Rc::new(Cell::new(0));
    if hook {
        let (c,p)=(cells.clone(),prose.clone());
        doc.inline_hook(move |spans, cx| {
            let mark=if cx.table_cell {&c}else{&p};
            mark.set(mark.get()+1);
            spans
        });
    }
    app.root().add(&doc);
    (app,doc,cells,prose)
}
fn prelude() -> &'static str { "| Grüß | center | tail |\n| :--- | :---: | ---: |\n" }
fn table_row(i: usize) -> String {
    format!("| é-{i} | [url](https://example.com) | **result** |\n")
}

#[test]
fn plain_paragraphs_reuse_committed_prefix_but_streaming_table_reprocesses_cells() {
    let (prose_app,prose_doc,_,prose_marks)=app(true,100,180);
    let (table_app,table,marks,_)=app(true,100,180);
    table.set_markdown(prelude());
    let mut cumulative=0;
    let mut got=Vec::new();
    for i in 0..64 {
        prose_doc.append(&format!("**row {i}**: [url](https://example.com)\n\n"));
        let before=marks.get();
        table.append(&table_row(i));
        let calls=marks.get()-before;
        got.push(calls);
        cumulative+=calls;
    }
    let _ = prose_app.render();
    let _ = table_app.render();
    assert_eq!(table.markdown().lines().count(),66);
    println!("64 table appends: first 5 cell-hook invocation counts {:?}, last 5 {:?}, total {cumulative}; 64 independent paragraph updates yielded {} prose hooks", &got[..5], &got[59..], prose_marks.get());
    assert!(cumulative>4096,"expected repeated table-wide cell projection");
    assert!(prose_marks.get()<134,"committed prose is not reprocessed on each append");
}

#[test]
fn terminal_result_matches_one_shot_after_split_delimiter_url_and_row() {
    let (live_app,live,_,_)=app(false,60,40);
    let (final_app,one,_,_)=app(false,60,40);
    let chunks=[
        "| Grüß | center | tail |\n| :--- | :",
        "---: | ---: |\n| 如 | [url](https://example.com",
        "/) | **short** |\n| длинное | x | **last",
        "** |\n\n```text\nfinis",
        "hed\n```",
    ];
    for chunk in chunks { live.append(chunk); live_app.present().unwrap(); }
    live.streaming(false);
    one.streaming(false).set_markdown(chunks.concat());
    let before=live_app.render();
    let after=final_app.render();
    assert_eq!(before.text(),after.text());
    assert_eq!(format!("{:?}",before.cells),format!("{:?}",after.cells));
    assert_eq!(live.block_rows(),one.block_rows());
    assert!(before.text().contains("длинное") && before.text().contains("finished"));
    println!("capture text, cell style/link metadata and block-row geometry agree after 5 split frames + finish");
}

#[test]
fn last_cell_changes_old_row_layout_in_content_width_mode() {
    use opentui::widget::{ColumnWidthMode, MarkdownTableOptions};
    let (app,doc,_,_)=app(false,60,24);
    doc.table_options(MarkdownTableOptions {width_mode:Some(ColumnWidthMode::Content),..Default::default()});
    doc.set_markdown("| L | R |\n| :--- | ---: |\n| l | r |\n");
    let before=app.render().text();
    doc.append("| left payload wider than header | tail1234 |\n");
    let after=app.render().text();
    let header=|text:&str| text.lines().find(|line| line.contains('L')&&line.contains('R')).unwrap().to_owned();
    println!("first header before {:?} then {:?}",header(&before),header(&after));
    assert_ne!(header(&before),header(&after),"table widths can change prior rows; cannot skip global layout unconditionally");
}

#[test]
fn bounded_table_timing() {
    #[repr(C)] struct Timespec{i:i64,n:i64}
    unsafe extern "C" { fn clock_gettime(clock:i32,t:*mut Timespec)->i32; }
    fn cpu() -> f64 {let mut t=Timespec{i:0,n:0}; assert_eq!(unsafe {clock_gettime(3,&mut t)},0); t.i as f64*1000.0+t.n as f64/1e6}
    for n in [64,128] {
        let mut samples=[Vec::new(),Vec::new(),Vec::new()];
        for attempt in 0..5 {
            for k in 0..3 {
                let mode=(k+attempt)%3; 
                let (app,doc,_,_)=app(false,100,38);
                let table=prelude();
                let rows: Vec<_>=(0..n).map(table_row).collect();
                let start=cpu();
                match mode {
                    0=>{for i in 0..n {doc.append(&format!("**é-{i}** [url](https://example.com) **result**\n\n"));app.present().unwrap();}}
                    1=>{doc.set_markdown(table);for row in &rows {doc.append(row);app.present().unwrap();}}
                    _=>{doc.set_markdown(table); for batch in rows.chunks(8) {doc.append(&batch.concat());app.present().unwrap();}}
                }
                doc.streaming(false);
                app.present().unwrap();
                samples[mode].push(cpu()-start);
            }
        }
        for s in &mut samples {s.sort_by(f64::total_cmp);}
        println!("{n} rows; thread CPU feed+headless present medians of 5: prose/frame {:.2} ms; table/frame {:.2} ms; table/8 rows per frame {:.2} ms; ranges {:?}",
            samples[0][2],samples[1][2],samples[2][2],samples.each_ref().map(|v|(v[0],v[4])));
    }
}

#[test]
fn native_change_log_distinguishes_new_table_cells_from_previous_rows() {
    use opentui::{native::Context,sys};
    struct Doc<'a>{ctx:&'a Context, h:sys::ot_handle}
    impl Drop for Doc<'_> {
        fn drop(&mut self){ // SAFETY: owns one document, destroyed while TestApp context is alive.
            let _=unsafe{sys::ot_markdown_destroy(self.ctx.as_raw(), &self.h)};
        }
    }
    impl Doc<'_> {
        fn append(&self,text:&str) -> (u32,Vec<sys::ot_markdown_block>) {
            let ctx=self.ctx.as_raw(); let mut res=sys::ot_markdown_result::default();
            // SAFETY: valid document/context and UTF-8 slice, output structs and queried allocation bound the writes.
            unsafe {
                assert_eq!(sys::ot_markdown_append(ctx,&self.h,text.as_ptr(),text.len() as u32,&mut res),sys::OT_OK);
                let mut size=0;
                assert_eq!(sys::ot_markdown_read_changes(ctx,&self.h,std::ptr::null_mut(),0,&mut size),sys::OT_OK);
                let mut blocks=vec![sys::ot_markdown_block::default();size as usize];
                assert_eq!(sys::ot_markdown_read_changes(ctx,&self.h,blocks.as_mut_ptr(),size,&mut size),sys::OT_OK);
                blocks.truncate(size as usize);
                (res.removed_from_index,blocks)
            }
        }
    }
    let app=TestApp::new(80,24);
    let ctx=app.session().context();
    let mut h=sys::ot_handle::default();
    let opts=sys::ot_markdown_options{struct_size:std::mem::size_of::<sys::ot_markdown_options>() as u32,
        abi_version:sys::OT_CONTEXT_ABI_VERSION,flags:sys::OT_MD_CONCEAL|sys::OT_MD_HYPERLINKS,..Default::default()};
    // SAFETY: App owns the live context and options/handle are valid stack structs.
    assert_eq!(unsafe{sys::ot_markdown_create(ctx.as_raw(),&opts,&mut h)},sys::OT_OK);
    let doc=Doc{ctx,h};
    let (_,header)=doc.append(prelude());
    let cells=|blocks:&[sys::ot_markdown_block]| blocks.iter().filter(|b| u32::from(b.kind)==sys::OT_MD_TABLE_CELL).map(|b|b.index).collect::<Vec<_>>();
    let mut known=cells(&header);
    let mut repeated=0; let mut new=0; let mut removes=0;
    for row in 0..64 {
        let (removed,changes)=doc.append(&table_row(row));
        removes+=usize::from(removed!=u32::MAX);
        for index in cells(&changes) {
            if known.contains(&index) { repeated+=1; } else { known.push(index);new+=1; }
        }
    }
    println!("64 complete appended rows: old changed-cell reports={repeated}, new changed cells={new}, removals={removes}; final cell count={}",known.len());
    assert_eq!(new,192);
    assert_eq!(repeated,0);
    assert_eq!(removes,0);
}

fn exact_feed(doc:&Markdown, source:&str) {
    let src=source.trim();
    match doc.with_markdown(|old| (!old.eq(src)).then(|| src.starts_with(old).then_some(old.len()))) {
        Some(Some(n)) if n != 0 => { doc.append(&src[n..]); }
        Some(_) => { doc.set_markdown(src); }
        None => {}
    }
}
fn capture_hash(app:&TestApp, doc:&Markdown, h:&mut std::collections::hash_map::DefaultHasher) {
    use std::hash::Hash;
    let capture=app.render();
    format!("{:?}",capture.cells).hash(h);
    doc.block_rows().hash(h);
    app.app().selected_text().hash(h);
}
#[test]
fn native_digest_controls() {
    use std::hash::Hasher;
    let mut h=std::collections::hash_map::DefaultHasher::new();
    for width in [28,61,100] {
        for hooked in [false,true] {
            let (app,doc,marks,_)=app(hooked,width,64);
            let mut source=prelude().to_owned();
            exact_feed(&doc,&source);
            capture_hash(&app,&doc,&mut h);
            for i in 0..24 {
                let row=if i==15 {"| wider especially long width | [chat](https://example.com) | <raw> · 汉语 |\n".to_owned()}
                        else {table_row(i)};
                for chunk in row.as_bytes().chunk_by(|a,b| a.is_ascii()==b.is_ascii()) {
                    source.push_str(std::str::from_utf8(chunk).unwrap());
                    exact_feed(&doc,&source);
                    capture_hash(&app,&doc,&mut h);
                }
                if i==3 {app.resize(width+5,60);capture_hash(&app,&doc,&mut h);}
                if i==10 {app.drag((3,3),(8,6));capture_hash(&app,&doc,&mut h);}
                if i==18 {doc.conceal(false);capture_hash(&app,&doc,&mut h);}
                if i==21 {doc.conceal(true);capture_hash(&app,&doc,&mut h);}
            }
            source.push_str("\n```text\nEOF — done\n```");
            exact_feed(&doc,&source);
            capture_hash(&app,&doc,&mut h);
            doc.streaming(false);
            capture_hash(&app,&doc,&mut h);
            assert_eq!(doc.markdown(),source.trim());
            source=source.replace("wider especially","corrected");
            exact_feed(&doc,&source);
            capture_hash(&app,&doc,&mut h);
            doc.streaming(true);
            exact_feed(&doc,&format!("{source}\n\nnew"));
            capture_hash(&app,&doc,&mut h);
            use std::hash::Hash;
            marks.get().hash(&mut h);
        }
    }
    println!("native fixture capture/style/block coordinates digest {:016x}",h.finish());
}

#[test]
fn table_path_trimmed_cpu_and_bytes() {
    #[repr(C)] struct Timespec{i:i64,n:i64}
    unsafe extern "C" { fn clock_gettime(clock:i32,t:*mut Timespec)->i32; }
    fn cpu() -> f64 {let mut t=Timespec{i:0,n:0}; assert_eq!(unsafe {clock_gettime(3,&mut t)},0); t.i as f64*1000.0+t.n as f64/1e6}
    for mode in ["newline_rows","trimmed_rows","trimmed_7_scalars","trimmed_31_scalars"] {
        let mut samples=Vec::new();
        let rows=(0..128).map(table_row).collect::<String>();
        let mut cuts=Vec::new();
        if mode.ends_with("_rows") {
            let mut at=0;
            for row in rows.split_inclusive('\n') {cuts.push(at..at+row.len());at+=row.len();}
        } else {
            let chunk=if mode.contains("31"){31}else{7};
            let starts=rows.char_indices().step_by(chunk).map(|(at,_)|at).chain([rows.len()]).collect::<Vec<_>>();
            cuts.extend(starts.windows(2).map(|p|p[0]..p[1]));
        }
        for _ in 0..5 {
            let (app,doc,_,_)=app(false,100,38);
            let mut source=prelude().to_owned();
            let mut requested_chars=source.len();
            let start=cpu();
            doc.set_markdown(source.as_str());
            for r in &cuts {
                let piece=&rows[r.clone()];
                if mode=="newline_rows" {doc.append(piece);}
                else {source.push_str(piece);exact_feed(&doc,&source);}
                requested_chars+=piece.len();
                app.present().unwrap();
            }
            doc.streaming(false);
            app.present().unwrap();
            samples.push(cpu()-start);
            assert_eq!(requested_chars,prelude().len()+rows.len());
        }
        samples.sort_by(f64::total_cmp);
        println!("mode {mode}: {} bytes / {} chunks, CPU {:.2} [{:.2}..{:.2}]ms",
            prelude().len()+rows.len(),cuts.len(),samples[2],samples[0],samples[4]);
    }
}
