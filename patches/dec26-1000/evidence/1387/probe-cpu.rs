include!("extracted.rs");
fn cpu_ns()->u128 {let t=rustix::time::clock_gettime(rustix::time::ClockId::ThreadCPUTime);t.tv_sec as u128*1_000_000_000+t.tv_nsec as u128}
fn snapshot(n:usize,fields:usize,duplicate:bool)->ConfigBuilderSnapshot {
    let mut s=ConfigBuilderSnapshot::default();
    s.model_modules=(0..n).map(|i| {
        let id=if duplicate && i>0 && i%17==0 {i-1} else {i};
        ConfigBuilderModule{
            id:format!("openai-compatible-provider-profile-{id:05}"),
            slot:MODEL_SLOT.into(),
            description:Some(format!("Профиль модели номер {id}")),
            config_schema:(i%11!=0).then(||ModuleConfigSchema{
                fields:(0..fields).map(|f|ConfigField::new(
                    &format!("field_{i}_{f}"),
                    if f%3==0 {"Таймаут"} else {"Продвинутый параметр"},
                    "Сетевой параметр подключения провайдера и обращения к сервису",
                    ConfigValueSchema::text()
                )).collect()
            }),
            ..Default::default()
        }
    }).collect();
    s
}
fn parity(s:&ConfigBuilderSnapshot) {
    for (row, schema) in module_schemas(&s.model_modules) {
        let reference=module_info(s,MODEL_SLOT,&row.id).unwrap().schema;
        assert_eq!(schema.map(|x|x as *const _),reference.map(|x|x as *const _));
    }
}
fn row(finder:&mut Finder,id:&str,schema:Option<&ModuleConfigSchema>,lookup_only:bool)->usize {
    if lookup_only { return black_box(schema).map_or(0, |x|x.fields.len()); }
    let providers="Провайдеры";
    finder.add_lazy(id,providers,&[],||Hit::new(id,providers));
    let Some(schema)=schema else{return 0};
    if schema.fields.is_empty(){return 0}
    let place=format!("{providers} · {id}");
    for field in &schema.fields {
        finder.add_lazy(&field.title,&place,&[&field.key,&field.description,"",""],||Hit::new(&field.title,&place));
    }
    schema.fields.len()
}
fn search(s:&ConfigBuilderSnapshot,query:&str,mode:usize,lookup_only:bool)->(usize,usize,usize) {
    let mut f=Finder::new(query);
    let mut count=0;
    if mode==0 {
        for m in &s.model_modules { count+=row(&mut f,&m.id, module_info(s,MODEL_SLOT,&m.id).and_then(|x|x.schema),lookup_only);}
    } else {
        for (m,schema) in module_schemas(&s.model_modules){ count+=row(&mut f,&m.id,schema,lookup_only);}
    }
    let hits=f.finish();
    (count,hits.len(),hits.iter().map(|h|h.title.len()+h.place.len()).sum())
}
fn run(s:&ConfigBuilderSnapshot,q:&str,mode:usize,lookup:bool,reps:usize)->(u128,usize){
    let st=cpu_ns();
    let mut value=0usize;
    for _ in 0..reps {
        let (a,b,c)=black_box(search(black_box(s),black_box(q),mode,lookup)); value=value.wrapping_add(a+b+c);
    }
    (cpu_ns()-st,value)
}
fn main(){
    for n in [0,1,2,16,63,64,65,256,1024,4096] {for f in [0,4] {for d in [false,true] {
        let s=snapshot(n,f,d); parity(&s);
        for q in ["таймаут","сеть несуществующий", "профиль"]{assert_eq!(search(&s,q,0,false),search(&s,q,1,false));}
    }}}
    for n in [4,16,63,64,65,256,1024,4096] {
        for fields in [0,4] {
            let mut s=snapshot(n,fields,true); s.model_modules.reverse();
            for (q,lookup) in [("n/a",true),("таймаут",false),("несуществующий",false)] {
                let pilot=run(&s,q,0,lookup,10).0;
                let reps=(20_000_000u128*10/pilot.max(1)).clamp(2,10000) as usize;
                for pair in 0..7 {
                    let mut out=[(0,0);3];
                    for k in 0..3 {
                        let index=(k+pair)%3;
                        out[index]=run(&s,q,usize::from(index==2),lookup,reps);
                    }
                    assert_eq!(out[0].1,out[1].1);assert_eq!(out[0].1,out[2].1);
                    println!("{n},{fields},{q},{lookup},{pair},{reps},{},{},{}",out[0].0,out[1].0,out[2].0);
                }
            }
        }
    }
}
