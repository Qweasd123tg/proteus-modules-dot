fn main(){
    let args:Vec<String>=std::env::args().collect();let scenario=&args[1];let n=args[2].parse::<usize>().unwrap();
    let mut source=match scenario.as_str(){"default"=>"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"100%\" height=\"100%\">".to_owned(),"fixed"=>"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"640\" height=\"360\">".to_owned(),"viewbox"=>"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 2048 1024\">".to_owned(),_=>panic!("scenario")};
    for i in 0..n{source.push_str(&format!("\n<rect x=\"{}\" y=\"{}\" width=\"1\" height=\"1\" fill=\"#abc\"/><text x=\"{}\" y=\"{}\">measurement {i}: &quot;тест&quot; &amp; data</text>",i%640,i%360,i%640,i%360));}
    source.push_str("\n</svg>");
    let mut package=Visualizations::default();let root=package.svg("view",&source).unwrap();
    assert_eq!(root.get("source").unwrap().as_str(),Some(source.as_str()));
    let wire=serde_json::to_vec(&*root).unwrap();
    let mut compact=(*root).clone();compact["source"]=proteus_extension::json!({"input_source":"current_exact_request"});
    let desc=serde_json::to_vec(&compact).unwrap();
    let mut reconstructed:Value=serde_json::from_slice(&desc).unwrap();reconstructed["source"]=Value::String(source.clone());
    assert_eq!(wire,serde_json::to_vec(&reconstructed).unwrap());
    println!("scenario={scenario} n={n} input={} root={} desc={} width={} height={}",source.len(),wire.len(),desc.len(),root["width"],root["height"]);
    std::fs::write(format!("{}.svg",&args[3]),source).unwrap();std::fs::write(format!("{}.json",&args[3]),wire).unwrap();
}
