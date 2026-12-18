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


#[repr(C)] struct Timespec{i:i64,n:i64}
unsafe extern "C" { fn clock_gettime(clock:i32,t:*mut Timespec)->i32; }
fn cpu() -> f64 {
 let mut t=Timespec{i:0,n:0};
 assert_eq!(unsafe {clock_gettime(3,&mut t)},0);
 t.i as f64*1000.0+t.n as f64/1e6
}
#[derive(Clone, Copy, Debug)]
struct Schedule { append: usize, present: usize }
fn run(rows:&[String], schedule:Schedule, hook:bool, prose:bool, print_times:bool) -> (f64,f64,usize,(String,String,String)) {
  assert_eq!(schedule.present % schedule.append,0);
  let (app,doc,cells,paras)=app(hook,100,38);
  let mut feed=0.0;
  let mut render=0.0;
  if !prose {doc.set_markdown(prelude());}
  let fixed_marks=if prose{paras.get()} else {cells.get()};
  for group in rows.chunks(schedule.present) {
    for chunk in group.chunks(schedule.append) {
      let text=chunk.concat();
      let t=cpu(); doc.append(&text); feed+=cpu()-t;
    }
    let t=cpu(); app.present().unwrap(); render+=cpu()-t;
  }
  let marks=(if prose{paras.get()} else {cells.get()})-fixed_marks;
  let t=cpu(); doc.streaming(false); feed+=cpu()-t;
  let t=cpu(); app.present().unwrap(); render+=cpu()-t;
  let buffer=app.render();
  let rows=format!("{:?}",doc.block_rows());
  let state=(buffer.text(),format!("{:?}",buffer.cells),rows);
  if print_times { std::hint::black_box(&state); }
  (feed,render,marks,state)
}
#[test]
fn stock_control_feed_and_present_cross_product() {
  for n in [32,64,128] {
    let table_rows:Vec<_>=(0..n).map(table_row).collect();
    let prose_rows:Vec<_>=(0..n).map(|i|format!("**é-{i}** [url](https://example.com) **result**\n\n")).collect();
    let schedules = [Schedule{append:1,present:1}, Schedule{append:1,present:8},
                     Schedule{append:1,present:n}, Schedule{append:8,present:8},
                     Schedule{append:8,present:n}, Schedule{append:n,present:n}];
    for (prose,rows) in [(false,&table_rows),(true,&prose_rows)] {
      let (_,_,_,oracle)=run(rows,schedules[5],false,prose,false);
      let mut times=vec![Vec::new();schedules.len()];
      for i in 0..3 {
       for k in 0..schedules.len(){
        let mode=(i+k)%schedules.len();
        let (feed,present,_,observed)=run(rows,schedules[mode],false,prose,true);
        assert_eq!(observed,oracle);
        times[mode].push((feed,present));
       }
      }
      for (sched,t) in schedules.into_iter().zip(times) {
       let median=|mut values:Vec<f64>|{ values.sort_by(f64::total_cmp);values[1]};
       let (_,_,marks,shape)=run(rows,sched,true,prose,false);
       assert_eq!(shape,oracle);
       let f=median(t.iter().map(|x|x.0).collect());
       let r=median(t.iter().map(|x|x.1).collect());
       println!("matrix rows={n} prose={prose} append_rows={} present_rows={} hooks={marks} feed_ms={f:.3} present_ms={r:.3} all_ms={:.3}",sched.append,sched.present,median(t.iter().map(|x|x.0+x.1).collect()));
      }
    }
  }
}

#[test]
fn stock_partial_append_boundaries() {
  fn split_at_scalars(s:&str,n:usize)->Vec<&str> {
      let mut offsets=s.char_indices().step_by(n).map(|(p,_)|p).collect::<Vec<_>>();
      offsets.push(s.len());
      offsets.windows(2).map(|p|&s[p[0]..p[1]]).collect()
  }
  let complete = format!("{}{}\n\n```text\nfinished\n```\n",prelude(),(0..16).map(|i|format!("| 如-{i} | [url](https://example.com/ä?q={i}) | **длинное** |\n")).collect::<String>());
  let snap=|app:&TestApp,doc:&Markdown| {
      let c=app.render();(c.text(),format!("{:?}",c.cells),format!("{:?}",doc.block_rows()))
  };
  let (reference_app,reference,_,_)=app(false,100,38);
  reference.streaming(false).set_markdown(&complete);
  let oracle=snap(&reference_app,&reference);
  for scalars in [1,7,17,31,127,1024] {
      let (app,doc,marks,_)=app(true,100,38);
      let parts=split_at_scalars(&complete,scalars);
      let mut changes=0;
      let mut before=0;
      for chunk in &parts {
        doc.append(chunk);
        if marks.get()!=before { changes+=1; }
        before=marks.get();
      }
      doc.streaming(false);
      assert_eq!(snap(&app,&doc),oracle);
      println!("split size_scalars={scalars} bytes={} chunks={} chunks_with_table_hooks={changes} hook_calls_before_seal={before}",complete.len(),parts.len());
  }
}

#[test]
fn stock_native_partial_change_lifecycle() {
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
    use std::collections::HashSet;
    let input=format!("{}{}\n\n```text\nfinished\n```\n",prelude(),(0..16).map(|i|format!("| 如-{i} | [url](https://example.com/ä?q={i}) | **длинное** |\n")).collect::<String>());
    for scalars in [1,7,17,31,127,1024] {
      let app=TestApp::new(80,24);
      let ctx=app.session().context();
      let mut h=sys::ot_handle::default();
      let opts=sys::ot_markdown_options{struct_size:std::mem::size_of::<sys::ot_markdown_options>() as u32,
          abi_version:sys::OT_CONTEXT_ABI_VERSION,flags:sys::OT_MD_CONCEAL|sys::OT_MD_HYPERLINKS,..Default::default()};
      assert_eq!(unsafe{sys::ot_markdown_create(ctx.as_raw(),&opts,&mut h)},sys::OT_OK);
      let doc=Doc{ctx,h};
      let mut end_points=input.char_indices().step_by(scalars).map(|(p,_)|p).collect::<Vec<_>>();
      end_points.push(input.len());
      let mut known = HashSet::new();
      let mut table_changed=0;
      let mut no_removal_new_cells=0;
      let mut old_surviving_cell_change=0;
      let mut removed_tail_cells=0;
      let mut removal_frames=0;
      for span in end_points.windows(2) {
        let (removed,changes)=doc.append(&input[span[0]..span[1]]);
        let before=known.len();
        if removed!=u32::MAX {known.retain(|&index|index<removed);removal_frames+=1;}
        let had_tail_removal=known.len()!=before;
        removed_tail_cells+=before-known.len();
        let mut new_cells=0;
        let mut retouched=0;
        for cell in changes.iter().filter(|b|u32::from(b.kind)==sys::OT_MD_TABLE_CELL) {
            if known.insert(cell.index) {new_cells+=1;} else { retouched+=1; }
        }
        old_surviving_cell_change+=retouched;
        if had_tail_removal || retouched!=0 || new_cells!=0 {table_changed+=1;}
        if removed==u32::MAX && retouched==0 && new_cells!=0 {no_removal_new_cells+=1;}
      }
      println!("native_split size_scalars={scalars} chunks={} table_activity_frames={table_changed} candidate_new_cell_frames={no_removal_new_cells} removal_frames={removal_frames} dropped_indexes={removed_tail_cells} old_survivor_cell_reports={old_surviving_cell_change} final_live_cell_indexes={}",end_points.len()-1,known.len());
      assert_eq!(known.len(),51);
    }
}

#[test]
fn stock_text_part_trim_suffix_control() {
    use opentui::{native::Context,sys};
    struct Doc<'a>{ctx:&'a Context, h:sys::ot_handle}
    impl Drop for Doc<'_> {
        fn drop(&mut self){ // SAFETY: owns one document, destroyed while TestApp context is alive.
            let _=unsafe{sys::ot_markdown_destroy(self.ctx.as_raw(), &self.h)};
        }
    }
    impl Doc<'_> {
        fn feed(&self,text:&str,initial:bool) -> (u32,Vec<sys::ot_markdown_block>) {
            let ctx=self.ctx.as_raw(); let mut res=sys::ot_markdown_result::default();
            // SAFETY: valid document/context and UTF-8 slice, output structs and queried allocation bound the writes.
            unsafe {
                let f=if initial {sys::ot_markdown_set} else {sys::ot_markdown_append};
                assert_eq!(f(ctx,&self.h,text.as_ptr(),text.len() as u32,&mut res),sys::OT_OK);
                let mut size=0;
                assert_eq!(sys::ot_markdown_read_changes(ctx,&self.h,std::ptr::null_mut(),0,&mut size),sys::OT_OK);
                let mut blocks=vec![sys::ot_markdown_block::default();size as usize];
                assert_eq!(sys::ot_markdown_read_changes(ctx,&self.h,blocks.as_mut_ptr(),size,&mut size),sys::OT_OK);
                blocks.truncate(size as usize);
                (res.removed_from_index,blocks)
            }
        }
    }
    use std::collections::{HashSet,HashMap};
    let leading=" \t\n";
    let mut input=format!("{leading}{}",prelude());
    let mut row_boundaries=vec![input.len()];
    for i in 0..64 {
        input.push_str(&format!("| 如-{i} | [url](https://example.com/ä?q={i}) | **длинное** | \n"));
        row_boundaries.push(input.len());
    }
    let snap=|app:&TestApp,doc:&Markdown| {
        let c=app.render();(c.text(),format!("{:?}",c.cells),format!("{:?}",doc.block_rows()))
    };
    let (expected_app,expected_widget,_,_)=app(false,100,38);
    expected_widget.streaming(false).set_markdown(input.trim());
    let expected=snap(&expected_app,&expected_widget);
    for (name,ends) in [
        ("full_rows",row_boundaries),
        ("seven_scalars", input.char_indices().skip(7).step_by(7).map(|(p,_)|p).chain([input.len()]).collect()),
        ("thirtyone_scalars",input.char_indices().skip(31).step_by(31).map(|(p,_)|p).chain([input.len()]).collect()),
    ] {
      let (view_app,widget,calls,_)=app(true,100,38);
      let parser_app=TestApp::new(80,24);
      let ctx=parser_app.session().context();
      let mut h=sys::ot_handle::default();
      let opts=sys::ot_markdown_options{struct_size:std::mem::size_of::<sys::ot_markdown_options>() as u32,
          abi_version:sys::OT_CONTEXT_ABI_VERSION,flags:sys::OT_MD_CONCEAL|sys::OT_MD_HYPERLINKS,..Default::default()};
      assert_eq!(unsafe{sys::ot_markdown_create(ctx.as_raw(),&opts,&mut h)},sys::OT_OK);
      let doc=Doc{ctx,h};
      let mut old_cells = HashSet::new();
      let mut old_rows=HashSet::new();
      let mut old_descriptors=HashMap::new();
      let mut only_last_old_row=0;
      let mut earlier_old_row=0;
      let mut descriptor_changed_frames=0;
      let mut proxy_total_rows=0;
      let mut proxy_max_rows=0;
      let mut proxy_total_cells=0;
      let mut proxy_max_cells=0;
      let mut table_frames=0;
      let mut candidate_new_cells=0;
      let mut candidate_complete_rows=0;
      let mut changed_old_frame=0;
      let mut removals=0;
      let mut carries_old_newline=0;
      let mut before="";
      for end in &ends {
        let visible=input[..*end].trim();
        if visible==before {continue;}
        let suffix=visible.strip_prefix(before).expect("append monotonic");
        let init=before.is_empty();
        let (added,changes)=doc.feed(suffix,init);
        if init {widget.set_markdown(visible);} else {widget.append(suffix);}
        before=visible;
        if suffix.starts_with('\n') || suffix.starts_with(" \n") {carries_old_newline+=1;}
        if added != u32::MAX {old_cells.retain(|&i|i<added);old_rows.retain(|&i|i<added);removals+=1;}
        let mut new_cell_count=0;
        let mut touched_old_cell=false;
        let mut touched_old_row=false;
        let mut new_row_set=HashSet::new();
        let mut new_cell_rows=Vec::new();
        let mut revised_rows=HashSet::new();
        let mut reported_rows=HashSet::new();
        let mut descriptors_differ=false;
        let previous_last=old_rows.iter().copied().max();
        for change in &changes {
          match u32::from(change.kind) {
              sys::OT_MD_TABLE_ROW => {
                  reported_rows.insert(change.index);
                  if old_rows.insert(change.index) {new_row_set.insert(change.index);} else {touched_old_row=true;}
              },
              sys::OT_MD_TABLE_CELL => {
                  if old_cells.insert(change.index) {new_cell_count+=1;new_cell_rows.push(change.parent_index);} else {
                     touched_old_cell=true;
                     revised_rows.insert(change.parent_index);
                     descriptors_differ|=old_descriptors.get(&change.index)!=Some(change);
                  }
                  old_descriptors.insert(change.index,*change);
                  reported_rows.insert(change.parent_index);
              },
              _=>{}
          }
        }
        if !init && (new_cell_count!=0 || touched_old_cell || touched_old_row || !new_row_set.is_empty()) {
          table_frames+=1;
          changed_old_frame+=usize::from(touched_old_cell);
          if touched_old_cell {
             if revised_rows.iter().copied().all(|row|Some(row)==previous_last) { only_last_old_row+=1; } else { earlier_old_row+=1; }
             descriptor_changed_frames+=usize::from(descriptors_differ);
          }
          if new_cell_count!=0 && !touched_old_cell && added==u32::MAX {
            candidate_new_cells+=1;
            if !touched_old_row && new_cell_count==3*new_row_set.len() && new_cell_rows.iter().all(|row|new_row_set.contains(row)) {candidate_complete_rows+=1;}
          }
        }
        if let Some(first)=reported_rows.iter().copied().min() {
            let rows=old_rows.iter().filter(|&&row|row>=first).count();
            let cells=old_descriptors.values().filter(|cell|cell.parent_index>=first && old_cells.contains(&cell.index)).count();
            proxy_total_rows+=rows;
            proxy_max_rows=proxy_max_rows.max(rows);
            proxy_total_cells+=cells;
            proxy_max_cells=proxy_max_cells.max(cells);
        }
        assert_eq!(widget.markdown(),visible);
      }
      let hook_before_seal=calls.get();
      widget.streaming(false);
      assert_eq!(snap(&view_app,&widget),expected);
      assert_eq!(old_cells.len(),195);
      println!("trim mode={name} source_frames={} table_material_frames={table_frames} loose_new_cells_no_old_cell_no_removal={candidate_new_cells} strict_whole_new_rows={candidate_complete_rows} changed_old_cell_frames={changed_old_frame} last_only={only_last_old_row} earlier_old_row={earlier_old_row} revised_descriptor_frames={descriptor_changed_frames} removal_frames={removals} next_suffix_carries_prior_newline={carries_old_newline} stock_projection_hooks_before_seal={hook_before_seal} proxy_total_rows={proxy_total_rows} proxy_max_rows={proxy_max_rows} proxy_total_cells={proxy_total_cells} proxy_max_cells={proxy_max_cells}", ends.len());
    }
}
