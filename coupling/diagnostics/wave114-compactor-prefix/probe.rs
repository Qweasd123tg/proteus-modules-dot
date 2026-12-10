
#[cfg(test)]
mod w114_oracle {
    use super::*;
    use std::{
        alloc::{GlobalAlloc, Layout, System},
        sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
    };

    struct CountAlloc;
    #[global_allocator]
    static GLOBAL: CountAlloc = CountAlloc;
    static ACTIVE: AtomicBool=AtomicBool::new(false);
    static ALLOC:AtomicUsize=AtomicUsize::new(0);
    static BYTES:AtomicUsize=AtomicUsize::new(0);
    unsafe impl GlobalAlloc for CountAlloc {
        unsafe fn alloc(&self,layout:Layout)->*mut u8 {
            if ACTIVE.load(Relaxed) {
                ALLOC.fetch_add(1,Relaxed);
                BYTES.fetch_add(layout.size(),Relaxed);
            }
            unsafe {System.alloc(layout)}
        }
        unsafe fn dealloc(&self,ptr:*mut u8,layout:Layout) {unsafe {System.dealloc(ptr,layout)}}
    }
    fn measured<T>(f:impl FnOnce()->T)->(T,usize,usize){
        ALLOC.store(0,Relaxed);BYTES.store(0,Relaxed);ACTIVE.store(true,Relaxed);
        let v=f();
        ACTIVE.store(false,Relaxed);
        (v,ALLOC.load(Relaxed),BYTES.load(Relaxed))
    }

    #[test]
    fn generated_summary_marker_is_exact_and_selection_is_unchanged() {
        let wit= format!("{SUMMARY_PREFIX}\n");
        for content in [
            format!("{SUMMARY_PREFIX}\n\n内容\u{1f980}"),
            format!("{SUMMARY_PREFIX}\n"),
            SUMMARY_PREFIX.to_owned(),
            format!("{SUMMARY_PREFIX}\r\n"),
            format!("{SUMMARY_PREFIX} x\n"),
            format!("　\n {SUMMARY_PREFIX}\n"),
            "<turn_aborted> truncated".into(),
            "обычный вопрос".into(),
            "".into(),
        ] {
            assert_eq!(is_summary_message(&content),content.starts_with(&wit));
            let expected=if content.is_empty() { true } else {
                let trimmed=content.trim_start();
                !trimmed.starts_with("<turn_aborted>") && !trimmed.starts_with(&wit)
            };
            assert_eq!(is_real_user_message(&CanonicalMessage::text(MessageRole::User,content)),expected);
        }
        let ordinary=CanonicalMessage::text(MessageRole::User,"Как это устроено?");
        for count in [1,32,256,1024] {
            let history=vec![ordinary.clone();count];
            let (classified,a,b)=measured(||history.iter().filter(|message|is_real_user_message(message)).count());
            assert_eq!(classified,count);
            let (selected,sa,sb)=measured(||select_recent_user_messages(&history,crate::budget::user_message_budget_tokens()));
            assert_eq!(selected.messages,history);
            assert!(selected.replacements.is_empty());
            let projected=selected.messages.iter().map(|m|message_text(m).unwrap().into_owned()).collect::<Vec<_>>();
            println!("rows={count} classifier={a}/{b} selection={sa}/{sb} exact={}",projected.join("\n")=="Как это устроено?\n".repeat(count).trim_end());
        }
        // Real candidates separated by earlier summary and abort markers.
        let rejected = CanonicalMessage::text(MessageRole::User,format!("{SUMMARY_PREFIX}\nold"));
        let aborted = CanonicalMessage::text(MessageRole::User,"<turn_aborted>old");
        let later=CanonicalMessage::text(MessageRole::User,"Новее");
        let selection=select_recent_user_messages(&[ordinary.clone(),rejected,aborted,later.clone()],usize::MAX);
        assert!(selection.replacements.is_empty());
        assert_eq!(selection.messages,vec![ordinary,later]);
    }
}
