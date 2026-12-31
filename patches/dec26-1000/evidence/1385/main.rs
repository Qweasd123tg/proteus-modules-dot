struct Local{
 models:Option<Rc<ModelIndex>>,providers:Option<Arc<[ProviderInfo]>>,favorite:Vec<Model>,recent:Vec<Model>,current:Option<Model>,connected:bool,
}
impl Local{
 fn model_index(&self)->Option<Rc<ModelIndex>>{self.models.clone()}
 fn providers<R>(&self,f:impl FnOnce(&[ProviderInfo])->R)->R{f(self.providers.as_deref().unwrap_or_default())}
 fn provider_snapshot(&self)->Option<Arc<[ProviderInfo]>>{self.providers.clone()}
 fn favorite(&self)->Vec<Model>{self.favorite.clone()}
 fn recent(&self)->Vec<Model>{self.recent.clone()}
 fn current(&self)->Option<Model>{self.current.clone()}
 fn connected(&self)->bool{self.connected}
}
fn make_local(n:usize)->Local{
 let providers:Arc<[ProviderInfo]>=(0..((n+49)/50).max(1)).map(|i|serde_json::from_value(serde_json::json!({"id":format!("p{i}"),"name":format!("Provider {i}"),"integrationID":format!("i{i}"),"activation":"auto","package":"@test"})).unwrap()).collect::<Vec<_>>().into();
 let models:Arc<[ModelInfo]>=(0..n).map(|i|serde_json::from_value(serde_json::json!({
   "id":format!("m{i}"),"modelID":format!("m{i}"),"providerID":format!("p{}",i/50),"name":format!("Model {i} v2.1"),"status":"active","enabled":true,
   "capabilities":{"tools":true,"input":["text"],"output":["text"]},"cost":[{"input":10.,"output":20.,"cache":{"read":0.,"write":0.}}],
   "limit":{"context":200000,"output":32000},"time":{"released":1730000000000_i64},"variants":[{"id":"high"},{"id":"low"}],"family":format!("family {}",i/3)
 })).unwrap()).collect::<Vec<_>>().into();
 Local{models:Some(Rc::new(ModelIndex::new(models))),providers:Some(providers),favorite:if n>0{vec![Model::new("p0","m0")]}else{vec![]},recent:if n>1{vec![Model::new("p0","m1")]}else{vec![]},current:if n>0{Some(Model::new("p0","m0"))}else{None},connected:true}
}
fn mutate(local:&mut Local,mode:&str,i:usize) {
 match mode{
 "same"=>{},
 "connected"=>{local.connected=i%2==0;},
 "favorite"=>{if i%2==0{local.favorite.clear()}else{local.favorite.push(Model::new("p0","m0"));}},
 "recent"=>{if i%2==0{local.recent.clear()}else{local.recent.push(Model::new("p0","m1"));}},
 "current"=>{local.current=Some(Model::new("p0",if i%2==0{"m0"}else{"m1"}));},
 "provider"=>{let old=local.providers.as_ref().unwrap(); let mut v=old.to_vec();v[0].name.push('!');local.providers=Some(v.into());},
 "model"=>{let old=local.models.as_ref().unwrap().models();let mut v=old.to_vec();v[0].name.push('!');local.models=Some(Rc::new(ModelIndex::new(v.into())));},
 _=>unreachable!()
 }
}
fn signature(options:Vec<SelectOption<Model>>)->Vec<String>{options.into_iter().map(|x|{
 let detail=match x.detail{Some(select::Detail::Text(text))=>Some(text),_=>None};
 format!("{:?}",(x.title,x.value,x.category,x.description,x.search_description,x.search_footer,x.footer,x.footer_fg,x.title_spans,detail))
}).collect()}
#[test]
fn exact_catalog_reuse(){
 for n in [0,1,16,255,256,1024]{
  for mode in ["same","favorite","recent","current","provider","model","connected"]{
   if n==0 && mode!="same"{continue}
   let mut local=make_local(n);let favorites=local.favorite();
   let mut current=new::Catalog::new(&local,None,&favorites,Color::TRANSPARENT);
   for i in 0..3{
    mutate(&mut local,mode,i);
    if !current.same_inputs(&local,local.connected()){current=new::Catalog::new(&local,None,&favorites,Color::TRANSPARENT);}
    let old=old::Catalog::new(&local,None,&favorites,Color::TRANSPARENT);
    for query in [""," ","Model 2","p0/m1","m0 high","no matching"]{
      let expected=old.options(query);let actual=current.options(query);
      for option in &expected {assert_eq!(old.picked_variant(&option.value),current.picked_variant(&option.value));}
      assert_eq!(signature(expected),signature(actual),"{n} {mode} {query}");
    }
   }
  }
 }
}
fn memory()->(u64,u64){let s=std::fs::read_to_string("/proc/self/status").unwrap();let val=|k:&str|s.lines().find_map(|l|l.strip_prefix(k)).unwrap().split_whitespace().next().unwrap().parse().unwrap();(val("VmHWM:"),val("VmRSS:"))}
fn main(){
 let a:Vec<_>=std::env::args().collect();let old=a[1]=="old";let n:usize=a[2].parse().unwrap();let loops:usize=a[3].parse().unwrap();let mode=&a[4];let query=&a[5];let mut local=make_local(n);let favorites=local.favorite();let mut a0=old.then(||old::Catalog::new(&local,None,&favorites,Color::TRANSPARENT));let mut b0=(!old).then(||new::Catalog::new(&local,None,&favorites,Color::TRANSPARENT));
 let before=memory();let t=std::time::Instant::now();for i in 0..loops{
    mutate(&mut local,mode,i);
    if old{drop(a0.take());a0=Some(old::Catalog::new(&local,None,&favorites,Color::TRANSPARENT));black_box(a0.as_ref().unwrap().options(query));}
    else{if !b0.as_ref().unwrap().same_inputs(&local,local.connected()){drop(b0.take());b0=Some(new::Catalog::new(&local,None,&favorites,Color::TRANSPARENT));}black_box(b0.as_ref().unwrap().options(query));}
 }
 black_box((&a0,&b0));let elapsed=t.elapsed().as_nanos();let after=memory();println!("{elapsed} {} {} {} {}",before.0,before.1,after.0,after.1);
}
