//! Source template, assembled by verify.py. No application, network, or real session.
#![allow(dead_code,unused_imports)]
mod connection {
    use proteus_contracts::app_protocol::AppServerEvent;
    /*connection*/
    pub(crate) fn spawn_pump(api:super::ui::chat::Api, _:()) -> async_channel::Receiver<PumpItem> {
        api.used.set(api.used.get()+1);
        api.input
    }
}
mod transcript {
    /*transcript*/
}

mod ui {
  pub(crate) mod chat {
    use super::super::connection::PumpItem;
    use stream_batch::{BatchItem,ReadyBatch};
    use std::{cell::Cell,rc::Rc,marker::PhantomData};
    use proteus_contracts::app_protocol::AppServerEvent;
    mod stream_batch {
        /*stream*/
        mod tests {
            /*tests*/
            mod scheduling {
                /*scheduling*/
            }
            pub(in crate::ui::chat) fn sample(mode:usize,n:usize)->PumpItem {
                let mut item=match mode {
                    0=>PumpItem::Event(Box::new(AppServerEvent::UserMessageSubmitted{text:format!("ю{n}"),images:vec![]})),
                    1=>PumpItem::Event(text(n as u64)),
                    2=>match n%11 {
                        0=>PumpItem::Connected,
                        3=>PumpItem::Disconnected(format!("ошибка {n}")),
                        4=>PumpItem::Event(Box::new(snapshot("🌊",n as u64,10))),
                        7=>PumpItem::Event(Box::new(AppServerEvent::Shutdown)),
                        _=>PumpItem::Event(text(n as u64)),
                    },
                    _=>PumpItem::Event(text(n as u64)),
                };
                if mode==3 && n%5==2 {
                    let PumpItem::Event(e)=&mut item else{unreachable!()};
                    let AppServerEvent::Runtime{envelope}=e.as_mut() else{unreachable!()};
                    envelope.thread_id=id(99);
                }
                item
            }
        }
        pub(super) fn sample(mode:usize,n:usize)->PumpItem{tests::sample(mode,n)}
    }
    #[derive(Clone)]
    pub(crate) struct Api {
        pub(crate) input:async_channel::Receiver<PumpItem>,
        pub(crate) used:Rc<Cell<usize>>
    }
    struct Context<T>{calls:String,_marker:PhantomData<T>}
    struct Session{dir:()}
    struct Chat{
        api:Option<Api>, _pump:Option<async_channel::Receiver<PumpItem>>, session:Session,
        count:usize,groups:Vec<usize>,mode:usize,
    }
    mod pump{
        use super::*;
        pub(super) fn start(events:async_channel::Receiver<PumpItem>,cx:&mut Context<Chat>)->async_channel::Receiver<PumpItem>{
            cx.calls.push('P');
            events
        }
    }
    impl Chat{
        fn clear_error(&mut self,cx:&mut Context<Self>){cx.calls.push('C')}
        fn schedule_generation_metrics(&mut self,cx:&mut Context<Self>){
            assert!(self._pump.is_some() && self.api.is_some());
            cx.calls.push('M');
        }
        fn load_config(&mut self,cx:&mut Context<Self>){cx.calls.push('L')}
        fn event(&mut self,item:PumpItem){
            let expected=stream_batch::sample(self.mode,self.count);
            match (item,expected) {
                (PumpItem::Connected,PumpItem::Connected)=>{},
                (PumpItem::Disconnected(a),PumpItem::Disconnected(b))=>assert_eq!(a,b),
                (PumpItem::Event(a),PumpItem::Event(b))=>assert_eq!(serde_json::to_vec(&a).unwrap(),serde_json::to_vec(&b).unwrap()),
                _=>panic!("wrong FIFO item {}",self.count)
            }
            self.count+=1;
        }
        fn observe(&mut self,item:BatchItem){
            match item{
                BatchItem::Barrier(item)=>{self.groups.push(0);self.event(item)},
                BatchItem::Text(run)=>{
                    let events=run.into_events();self.groups.push(events.len());
                    for e in events {self.event(PumpItem::Event(e));}
                }
            }
        }
        /*attach*/
        /*apply*/
    }
    #[test]
    fn prepared_or_spawned_first_paint_and_overflow(){
        use std::io::Write;
        let mut report=std::io::BufWriter::new(std::fs::File::create("batches.txt").unwrap());
        let mut cases=0;let mut observed=0;
        for capacity in [0usize,128] {
          for n in [0usize,1,2,3,4,7,8,31,64,127,128,129,254,255,256,257,258,510,511,512,513,514,769,1024,10000] {
            if capacity!=0 && n>capacity {continue;}
            for mode in 0..4 {
             for prepared in [false,true] {
              for closed in [false,true] {
               let (tx,rx)=if capacity==0{async_channel::unbounded()}else{async_channel::bounded(capacity)};
               for i in 0..n {assert!(tx.try_send(stream_batch::sample(mode,i)).is_ok());}
               if closed { tx.close(); }
               let used=Rc::new(Cell::new(0));
               let mut chat=Chat{api:None,_pump:None,session:Session{dir:()},count:0,groups:vec![],mode};
               let mut cx=Context{calls:String::new(),_marker:PhantomData};
               let api=Api{input:rx.clone(),used:used.clone()};
               chat.attach_core(api, prepared.then(||rx.clone()),&mut cx);
               assert_eq!(used.get(),usize::from(!prepared));
               assert_eq!(cx.calls,"CPML");
               assert_eq!(chat.count,n.min(256));
               assert_eq!(rx.len(),n.saturating_sub(256));
               let live=chat._pump.as_ref().unwrap().clone();
               let mut lengths=vec![chat.count];
               let late=if !closed {3}else{0};
               for i in n..n+late {assert!(tx.try_send(stream_batch::sample(mode,i)).is_ok());}
               while let Ok(first)=live.try_recv(){
                   let prev=chat.count;
                   let batch=stream_batch::ready_batch(first,&live);
                   assert!(chat.apply_batch(batch,&mut cx));
                   assert_eq!(chat.count-prev,(n+late-prev).min(256));
                   lengths.push(chat.count-prev);
               }
               assert_eq!(chat.count,n+late);
               assert_eq!(cx.calls.matches('M').count(),lengths.len());
               assert_eq!(live.is_closed(),closed);
               assert!(rx.is_empty());
               if mode==1 { assert_eq!(chat.groups,lengths.iter().copied().filter(|l|*l>0).collect::<Vec<_>>()); }
               writeln!(report,"{capacity} {n} {mode} {prepared} {closed} {} {lengths:?} {:?}",cx.calls,chat.groups).unwrap();
               cases+=1; observed+=chat.count;
              }
             }
            }
          }
        }
        assert_eq!(cases,576);
        report.flush().unwrap();
        println!("cases {cases}; individually checked events {observed}");
    }
  }
}
