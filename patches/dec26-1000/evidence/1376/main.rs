fn input(entries:usize,budgets:usize)->UsageLimitsInfo{
 let mut info=prompt_label_tests::limits();let mut base=info.budgets.remove(1);let sample=base.models[0].clone();
 base.models=(0..entries).map(|i|{let mut item=sample.clone();item.model_id=if i==0{"chat".into()}else{format!("model-{i}")};item.name=format!("model title {i}");item}).collect();
 info.budgets=(0..budgets).map(|i|{let mut b=base.clone();b.id=format!("budget-{i}");b}).collect();
 info.workspace.name=Some("workspace".into());info.go=Some(UsageLimitsGo::default());info
}
#[inline(never)]fn old_go(state:&Option<Option<UsageLimitsInfo>>)->Option<UsageLimitsGo>{state.clone().flatten().and_then(|info|info.go.clone())}
#[inline(never)]fn new_go(state:&Option<Option<UsageLimitsInfo>>)->Option<UsageLimitsGo>{state.as_ref().map(|info|info.as_ref()).flatten().and_then(|info|info.go.clone())}
#[inline(never)]fn old_header(state:&Option<Option<UsageLimitsInfo>>)->Option<Option<(Option<String>,bool)>>{state.clone().map(|info|info.map(|info|(info.workspace.name.clone(),info.go.is_some())))}
#[inline(never)]fn new_header(state:&Option<Option<UsageLimitsInfo>>)->Option<Option<(Option<String>,bool)>>{state.as_ref().map(|info|info.as_ref()).map(|info|info.map(|info|(info.workspace.name.clone(),info.go.is_some())))}
#[inline(never)]fn old_sidebar(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<(String,bool)>{let info=info.clone();let usage=model_usage(&info,model,Some(provider))?;Some((format_dollars(usage.left),matches!(level(&usage,model),Level::Out|Level::Reached)))}
#[inline(never)]fn new_sidebar(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<(String,bool)>{let info=info.clone();sidebar_limit_label(&info,model,Some(provider))}
#[inline(never)]fn old_catalog(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<f64>{let info=info.clone();let catalog=CatalogUsage::new(&info);catalog.get(model,Some(provider)).map(|u|u.left)}
#[inline(never)]fn new_catalog(info:&UsageLimitsInfo,model:&ModelInfo,provider:&ProviderInfo)->Option<f64>{let catalog=CatalogUsage::new(info);catalog.get(model,Some(provider)).map(|u|u.left)}
#[test]fn same_projection(){for state in [None,Some(None),Some(Some(input(0,0))),Some(Some(input(4,1))),Some(Some(input(2048,4)))]{assert_eq!(old_go(&state),new_go(&state));assert_eq!(old_header(&state),new_header(&state));if let Some(Some(info))=state{let model=prompt_label_tests::model();let provider=prompt_label_tests::provider("opencode");assert_eq!(old_sidebar(&info,&model,&provider),new_sidebar(&info,&model,&provider));assert_eq!(old_catalog(&info,&model,&provider),new_catalog(&info,&model,&provider));for budget in &info.budgets{assert_eq!(old_limit_models(budget),limit_models(budget));}}}}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let entries:usize=a[2].parse().unwrap();let budgets:usize=a[3].parse().unwrap();let kind=&a[4];let loops:usize=a[5].parse().unwrap();let state=Some(Some(input(entries,budgets)));let info=state.as_ref().unwrap().as_ref().unwrap();let model=prompt_label_tests::model();let provider=prompt_label_tests::provider("opencode");
 let before=memory();let t=std::time::Instant::now();for _ in 0..loops{ match kind.as_str(){
 "go"=>{let f=if old{old_go}else{new_go};black_box(f(black_box(&state)));},
 "header"=>{let f=if old{old_header}else{new_header};black_box(f(black_box(&state)));},
 "sidebar"=>{let f=if old{old_sidebar}else{new_sidebar};black_box(f(black_box(info),black_box(&model),black_box(&provider)));},
 "catalog"=>{let f=if old{old_catalog}else{new_catalog};black_box(f(black_box(info),black_box(&model),black_box(&provider)));},
 "names"=>{let f=if old{old_limit_models}else{limit_models};black_box(f(black_box(&info.budgets[0])));},
 _=>panic!()
 }}let ns=t.elapsed().as_nanos();let after=memory();println!("{ns} {} {} {} {}",before.0,before.1,after.0,after.1);}
