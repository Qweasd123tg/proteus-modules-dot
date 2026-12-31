use serde_json::{json,Value};
use proteus_contracts::app_protocol::config_builder::ConfigBuilderSnapshot;
fn next(seed:&mut u64)->u64 {*seed=seed.wrapping_mul(6364136223846793005).wrapping_add(1);*seed}
fn main(){
 let mut seed=27;
 for k in 0..500 {
  let mut s=ConfigBuilderSnapshot::default();
  for slot in ["tool","model","context"] { for m in ["a","b"] {if next(&mut seed)%5!=0{s.module_config.entry(slot.into()).or_default().insert(m.into(),json!({"a":{"existing":1,"k":true},"b":null,"c":{},"d":[]}));}}}
  let bas_a=old::Draft::from_snapshot(&s); let bas_b=new::Draft::from_snapshot(&s);
  let mut a=bas_a.clone(); let mut b=bas_b.clone();
  for i in 0..40 {
   let slot=["tool","model","context","new"][(next(&mut seed)%4) as usize];
   let m=["a","b","new"][(next(&mut seed)%3) as usize];
   let key=["a","b","c","d","new"][(next(&mut seed)%5) as usize];
   let mut pa=old::FieldPath::new(slot,m,key);let mut pb=new::FieldPath::new(slot,m,key);
   if next(&mut seed)%2==0 {pa=pa.child("nested");pb=pb.child("nested");}
   let v=match next(&mut seed)%7 {0=>None,1=>Some(json!("x")),2=>Some(json!({})),3=>Some(json!(null)),4=>Some(json!([i,2,3])),_=>Some(json!(i))};
   let default=Some(&Value::Null);
   match next(&mut seed)%4 {
    0=>{a.reset_value(&pa,&bas_a);b.reset_value(&pb,&bas_b);}
    1=>{let x=json!({"replacement":v});a.set_module_config(slot,m,x.as_object().unwrap().clone());b.set_module_config(slot,m,x.as_object().unwrap().clone());}
    _=>{a.edit_value(&pa,v.clone(),default,&bas_a);b.edit_value(&pb,v,default,&bas_b);}
   }
   let check=|a:&old::Draft,b:&new::Draft| {assert_eq!(a.is_dirty(&bas_a),b.is_dirty(&bas_b));assert_eq!(serde_json::to_vec(&a.changes(&bas_a)).unwrap(),serde_json::to_vec(&b.changes(&bas_b)).unwrap());assert_eq!(serde_json::to_vec(&a.config).unwrap(),serde_json::to_vec(&b.config.iter().map(|(k,v)|(k,&**v)).collect::<std::collections::BTreeMap<_,_>>()).unwrap());};
   check(&a,&b);
   if i==20 {
    let submitted_a=a.clone();let submitted_b=b.clone();let mut accepted_a=a.clone();let mut accepted_b=b.clone();
    accepted_a.edit_value(&pa,Some(json!("ACK remote")),None,&bas_a); accepted_b.edit_value(&pb,Some(json!("ACK remote")),None,&bas_b);
    a.edit_value(&pa,Some(json!("local later edit")),None,&bas_a);b.edit_value(&pb,Some(json!("local later edit")),None,&bas_b);
    assert_eq!(a.rebase_acknowledged(&submitted_a,&accepted_a,[(slot,m)].into_iter()),b.rebase_acknowledged(&submitted_b,&accepted_b,[(slot,m)].into_iter()));check(&a,&b);check(&submitted_a,&submitted_b);check(&accepted_a,&accepted_b);
   }
  }
  assert_eq!(serde_json::to_vec(&bas_a.config).unwrap(),serde_json::to_vec(&bas_b.config.iter().map(|(k,v)|(k,&**v)).collect::<std::collections::BTreeMap<_,_>>()).unwrap());
  let _=k;
 }
 println!("20000 edits, 500 conflicting raw ACKs, baseline/sent owner and request parity");
}
