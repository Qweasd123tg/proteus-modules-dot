from pathlib import Path
base='''use std::{path::Path, rc::Rc};
type SharedString = String;
#[derive(Clone, PartialEq, Eq, Debug)]
enum ChatKey { Codex(String) }
struct OrderGroup;
struct Look {selected:bool, cursor:bool, depth:usize, branch_open:bool, branch_fits:bool}
enum ItemId {
    Heading(&'static str), Project(Rc<Path>), More(Rc<Path>), Archive, Session(Rc<ChatKey>), Empty
}
'''
helpers='''fn row(index:usize, depth:usize) -> Item {
    Item::new(Content::Session {
        key:Rc::new(ChatKey::Codex(format!("{index}"))),
        index,
        ordinal:index,
        look: Look{selected:false,cursor:false,depth,branch_open:false,branch_fits:true},
        has_children: false,
        order_group:None,
    })
}
fn snapshot(items:&[Item]) -> String {
    fn walk(output:&mut String, item:&Item) {
        let Content::Session{index,..}=item.content else {unreachable!()};
        output.push_str(&format!("{index}"));
        if let Some(fold)=&item.fold {
            output.push('(');
            output.push_str(&format!("{}:{}:{}:",fold.key,fold.open,fold.before));
            for child in &fold.body {walk(output,child);}
            output.push(')');
        }
        output.push(',');
    }
    let mut out=String::new();
    let mut shown=Vec::new();
    for (slot,item) in items.iter().enumerate(){
        walk(&mut out,item);
        item.cursor_targets(slot,&mut shown);
    }
    out.push_str(&format!("{shown:?}"));out
}
pub(super) fn from_seed(seed:u64, limit:usize, open:bool, before:bool) -> String {
    fn next(seed:&mut u64)->u64 {
        *seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1); *seed>>29
    }
    fn subtree(out:&mut Vec<Item>, seed:&mut u64, id:&mut usize, depth:usize, budget:usize) {
        *id+=1;
        let head=row(*id,depth);
        if depth==4 || next(seed)%3==0 {
            out.push(head);return;
        }
        let inner=next(seed) as usize%5;
        let mut body=Vec::new();
        for _ in 0..inner {subtree(&mut body,seed,id,depth+1,budget);}
        Fold{key:format!("group-{id}"),open:next(seed)%2==0,before:next(seed)%2==0,body}
            .append(head,out,budget);
    }
    let mut seed=seed; let mut id=0; let mut body=Vec::new();
    let n=next(&mut seed)%9;
    for _ in 0..n {subtree(&mut body,&mut seed,&mut id,1,limit);}
    let mut slots=Vec::new();
    Fold{key:"outer".into(),open,before,body}.append(row(0,0),&mut slots,limit);
    snapshot(&slots)
}
'''
counter='''std::thread_local! {static VISITS: std::cell::Cell<usize> = const {std::cell::Cell::new(0)};}
pub(super) fn visits(limit:usize, exact:bool)->usize{
    let mut inner=Vec::new();
    // These children become their own short, accepted folds before the
    // larger container decides whether to embed them together.
    for g in 0..limit {
        let body=(1..=limit).map(|i|row(g*(limit+1)+i+1,2)).collect();
        Fold{key:format!("inner-{g}"),open:false,before:false,body}
          .append(row(g*(limit+1)+1,1),&mut inner,limit);
    }
    assert_eq!(inner.len(),limit);
    VISITS.with(|n| n.set(0));
    let mut out=Vec::new();
    Fold{key:"outer".into(),open:true,before:false,body:inner}
         .append(row(0,0),&mut out,if exact {limit*(limit+1)} else {limit});
    assert_eq!(out.len(), if exact {1} else {limit+1});
    VISITS.with(std::cell::Cell::get)
}
'''
for side in ('A','B'):
    p=Path(side)
    source=(p/'src/ui/panels/sessions.rs').read_text()
    exact=source[source.index('struct Item {'):source.index('struct SessionLayout')]
    given=source[source.index('#[cfg(test)]\nmod tests'):]
    (p/'exact.rs').write_text(base+exact+given+'\n'+helpers)
    marker='    fn weight(&self) -> usize {\n' if side=='A' else '    fn spend_rows(&self, remaining: &mut usize) -> bool {\n'
    assert exact.count(marker)==1
    (p/'metered.rs').write_text(base+exact.replace(marker,marker+'        VISITS.with(|n| n.set(n.get() + 1));\n')+helpers+counter)
