use opentui::{
    prelude::*,
    testing::TestApp,
    widget::{ColumnWidthMode, Markdown, MarkdownTableOptions, MarkdownTableStyle, View},
};
const INITIAL: &str = "| Name | Alignment | Tail |\n| :--- | :---: | ---: |\n| anchor | **bold** | [old](https://example.invalid/old) |\n| wrap-me please past one cell | abc | terminal |\n";
const WIDE: &str = "| wider-than-the-old-column and wraps after terminal resize | 새 표 | [new](https://example.invalid/new) |\n";
fn setup(width:u16,height:u16) -> (TestApp,Markdown) {
    let app=TestApp::with_hyperlinks(width,height);
    app.set_verify(false);
    let doc=Markdown::new(&app).streaming(true).table_options(MarkdownTableOptions{
        width_mode:Some(ColumnWidthMode::Content), cell_padding_x:Some(1), ..Default::default()
    });
    app.root().add(&doc);
    doc.set_markdown(INITIAL);
    (app,doc)
}
fn exact(left:&TestApp, l:&Markdown, right:&TestApp,r:&Markdown) {
    let a=left.render(); let b=right.render();
    assert_eq!(a.text(),b.text());
    assert_eq!(format!("{:?}",a.cells), format!("{:?}",b.cells));
    assert_eq!(l.block_rows(),r.block_rows());
    assert_eq!(left.selected_text(),right.selected_text());
}
fn position(app:&TestApp,text:&str)->(u16,u16){
    let c=app.render();
    let text:Vec<_>=text.chars().map(|c|c.to_string()).collect();
    for y in 0..c.height {
        for x in 0..c.width {
            if text.iter().enumerate().all(|(i,w)|c.cell(x+i as u32,y).is_some_and(|cell|cell.symbol==*w)){
                return (x as u16,y as u16)
            }
        }
    }
    panic!("missing visible fixture {text:?}: {}",c.text());
}
#[test]
fn held_selection_and_previous_cell_geometry_reflow_on_wider_suffix() {
    let (a,l)=setup(38,30);
    let (b,r)=setup(38,30);
    exact(&a,&l,&b,&r);
    let before = l.block_rows();
    let pos=position(&a,"anchor");
    assert_eq!(pos,position(&b,"anchor"));
    for app in [&a,&b]{app.mouse(MouseEventKind::Down(MouseButton::Left), pos.0, pos.1);}
    l.append(WIDE);
    r.set_markdown(format!("{INITIAL}{WIDE}"));
    for app in [&a,&b]{app.resize(24,28);}
    exact(&a,&l,&b,&r);
    assert_ne!(before,l.block_rows());
    let focus=(pos.0+5,pos.1+4);
    for app in [&a,&b]{
        app.mouse(MouseEventKind::Drag(MouseButton::Left), focus.0, focus.1);
        app.mouse(MouseEventKind::Up(MouseButton::Left), focus.0, focus.1);
    }
    exact(&a,&l,&b,&r);
    assert!(a.selected_text().is_some());
}
#[test]
fn partial_row_then_finish_reopen_replacement_and_same_app_rehost() {
    let (a,l)=setup(44,36);
    let (b,r)=setup(44,36);
    let mut source=INITIAL.to_owned();
    for s in ["| partial `", "é漢🧪` | [pend](https://example.invalid/x", ") | a", " |\n"] {
        source.push_str(s);
        l.append(s);
        r.set_markdown(source.as_str());
        exact(&a,&l,&b,&r);
    }
    source.push_str("| tail left | partial right");
    l.append("| tail left | partial right");
    r.set_markdown(source.as_str());
    for doc in [&l,&r]{doc.streaming(false);}
    exact(&a,&l,&b,&r);
    for doc in [&l,&r]{doc.streaming(true);}
    exact(&a,&l,&b,&r);
    let replacement="| Other | Last |\n| ---: | :--- |\n| [kept](https://example.invalid/other) | terminal |\n";
    l.set_markdown(replacement);r.set_markdown(replacement);
    let pa=View::new(&a);let pb=View::new(&b);
    l.detach();r.detach();
    a.root().add(&pa);b.root().add(&pb);pa.add(&l);pb.add(&r);
    let opts=MarkdownTableOptions{style:MarkdownTableStyle::Columns,cell_padding_y:Some(1),..Default::default()};
    l.table_options(opts);r.table_options(opts);
    l.append("| second | **aaa** |\n");
    r.set_markdown(format!("{replacement}| second | **aaa** |\n"));
    exact(&a,&l,&b,&r);
    assert!(!a.render().text().contains("anchor"));
}

fn link_at(app:&TestApp,text:&str)->Option<String>{
    let (x,y)=position(app,text);
    app.session().link_id(x as i32,y as i32).unwrap().map(|id|app.session().context().link_url(id).unwrap())
}
#[test]
fn old_reference_target_and_osc8_are_not_inferred_from_append_operation_alone() {
    let (a,l)=setup(103,40);
    let (b,r)=setup(103,40);
    let source="| Plain | Links |\n| --- | --- |\n| [spec][later] | [knownmark](https://example.invalid/known) |\n";
    l.set_markdown(source);r.set_markdown(source);
    exact(&a,&l,&b,&r);
    assert_eq!(link_at(&a,"knownmark").as_deref(),Some("https://example.invalid/known"));
    assert_eq!(link_at(&a,"spec"),None);
    let body="| `unfinished漢🧪 | [suffix](https://example.invalid/suffix) |\n";
    l.append(body);r.set_markdown(format!("{source}{body}"));
    exact(&a,&l,&b,&r);
    assert_eq!(link_at(&a,"suffix").as_deref(),Some("https://example.invalid/suffix"));
    assert_eq!(link_at(&a,"suffix"),link_at(&b,"suffix"));
    let definition="\n[later]: https://example.invalid/later\n\n~~~text\nnot a table | **end**\n";
    l.append(definition);r.set_markdown(format!("{source}{body}{definition}"));
    exact(&a,&l,&b,&r);
    println!("late reference target immediately after append: {:?}",link_at(&a,"spec"));
    // A definition/fence outside the table is never a certified body-row append.
    l.streaming(false);r.streaming(false);
    exact(&a,&l,&b,&r);
    let fresh=Markdown::new(&b).table_options(MarkdownTableOptions {width_mode:Some(ColumnWidthMode::Content),cell_padding_x:Some(1),..Default::default()}).set_markdown(format!("{source}{body}{definition}"));
    r.detach(); b.root().add(&fresh);
    exact(&a,&l,&b,&fresh);
    let target=link_at(&a,"spec");
    assert_eq!(target,link_at(&b,"spec"));
    println!("late reference target resolved by pinned parser: {target:?}");
}

#[test]
fn native_compound_append_reports_late_reference_invalidating_old_cells() {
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
    let (_,initial)=doc.append("| X | Y |\n| :--- | ---: |\n| [spec][later] | old |\n");
    let cells=|blocks:&[sys::ot_markdown_block]| blocks.iter().filter(|b| u32::from(b.kind)==sys::OT_MD_TABLE_CELL).map(|b|b.index).collect::<Vec<_>>();
    let known=cells(&initial);
    assert_eq!(known.len(),4);
    let (removed,changes)=doc.append("| suffix | new row |\n\n[later]: https://example.invalid/later\n\n");
    let changed_cells=cells(&changes);
    let old_changed=changed_cells.iter().any(|index|known.contains(index));
    let old_removed=removed <= *known.last().unwrap();
    println!("compound append native known={known:?} changed={changed_cells:?} removed={removed}");
    assert!(old_changed || old_removed,"a reference definition outside the table should invalidate the existing prefix");
}
