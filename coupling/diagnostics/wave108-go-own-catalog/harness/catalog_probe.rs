mod catalog;
use crate::{ACTIVE, CALLS, LIVE, PEAK, REQUESTED, Relaxed};
use catalog::Models;
use serde_json::{Value, json};

fn fixture(seed: &[u8]) -> Value {
    let mut results = vec![];
    let mut rows = vec![
        json!({"data":[]}),
        json!({"data":[{"id":"duplicate","type":"embedding"},{"id":"duplicate","type":"chat","description":"c","modalities":{"input":["image/png","text"]},"limit":{"context":31,"input":53,"output":10},"capabilities":{"tools":{"supported":true}, "reasoning":{"supported":true,"effort":["low","high"]},"temperature":true}}]}),
        json!({"data":[{"id":"x","type":"chat","name":null,"status":"deprecated"},{"id":"y","type":"chat","name":"  n  ","limit":{"context":4},"capabilities":{"top_p":true}}]}),
        json!({"data":[{"id":"x","type":"chat","name":"\u{2003}\u{3000}"}]}),
        json!({"data":[{"id":"x","type":"chat"},{"id":"x","type":"chat"}]}),
        json!({"data":[{"id":" ","type":"chat"}]}),
        json!({"data":[{"id":"x","type":"chat","capabilities":{"reasoning":{"effort":["","high"]}}}]}),
        json!({"data":[{"id":"x","type":"chat","capabilities":{"reasoning":{"effort":["low","low"]}}}]}),
        json!({"data":[{"id":"x","type":"chat","capabilities":{"reasoning":{"effort":[" ","high"]}}}]}),
        json!({"data":[{"id":"x","type":"embedding"}]}),
        json!({"data":[{"id":"x","type":"chat","capabilities":{"reasoning":{"effort":[false]}}}]}),
        json!({"data":[{"id":"x","type":"defunct","modalities":{"input":["image",17]}},{"id":"y","type":"chat"}]}),
        json!({"data":[{"id":"x","type":"chat","description":null,"modalities":null}]}),
    ];
    rows.push(serde_json::from_slice(seed).unwrap());
    let mut bytes: Vec<_> = rows
        .into_iter()
        .map(|j| serde_json::to_vec(&j).unwrap())
        .collect();
    bytes.extend([
        b"".to_vec(),
        b"[]".to_vec(),
        b"null".to_vec(),
        b"{}".to_vec(),
        b"{\"data\":[{\"id\":\"x\",\"type\":\"chat\",\"type\":\"chat\"}]}".to_vec(),
    ]);
    for raw in bytes {
        let plain = Models::parse(&raw);
        let pair = Models::parse_with_catalog(&raw);
        let value = match (plain, pair) {
            (Ok(models), Ok((reloaded, catalog))) => {
                assert_eq!(
                    serde_json::to_vec(&catalog).unwrap(),
                    serde_json::to_vec(&models.catalog()).unwrap()
                );
                let descriptors: Vec<_> = catalog
                    .models
                    .iter()
                    .map(|info| {
                        let e = models.get(&info.id).unwrap();
                        let e2 = reloaded.get(&info.id).unwrap();
                        assert_eq!(e.descriptor(), e2.descriptor());
                        assert_eq!(e.sampling(), e2.sampling());
                        json!({"capabilities":e.descriptor(),"sampling":e.sampling()})
                    })
                    .collect();
                assert!(models.get("never-fixture").is_none());
                json!({"catalog":catalog,"metadata":descriptors})
            }
            (Err(a), Err(b)) => {
                assert_eq!(format!("{a:#}"), format!("{b:#}"));
                json!({"error":format!("{a:#}")})
            }
            other => panic!("mismatched paths {other:?}"),
        };
        results.push(value);
    }
    json!(results)
}
fn measure<F: FnOnce() -> T, T>(op: F) -> (usize, usize, isize, isize) {
    CALLS.store(0, Relaxed);
    REQUESTED.store(0, Relaxed);
    LIVE.store(0, Relaxed);
    PEAK.store(0, Relaxed);
    ACTIVE.store(true, Relaxed);
    let value = std::hint::black_box(op());
    ACTIVE.store(false, Relaxed);
    let stats = (
        CALLS.load(Relaxed),
        REQUESTED.load(Relaxed),
        PEAK.load(Relaxed),
        LIVE.load(Relaxed),
    );
    drop(value);
    stats
}
#[test]
fn exact_packages_and_status_and_ownership_probe() {
    let seed = include_bytes!("../../../../../../seed.json");
    let file = std::env::var_os("PROTEUS_PROBE_WIRE").unwrap();
    let wire = fixture(seed);
    println!(
        "{} catalog inputs, both call paths",
        wire.as_array().unwrap().len()
    );
    std::fs::write(file, serde_json::to_vec(&wire).unwrap()).unwrap();
    let big=serde_json::to_vec(&json!({"data":(0..1024).map(|n|json!({
        "id":format!("fixture-{n}"),"name":format!("fixture label #{n}"),
        "description":" a".repeat(320), "type":"chat", "capabilities":{"reasoning":{"supported":true,"effort":["low","normal","high"]}},
        "modalities":{"input":["text","image/png"]}
    })).collect::<Vec<_>>()})).unwrap();
    for (label, raw) in [
        ("packaged seed", &seed[..]),
        ("1024-row catalog", big.as_slice()),
    ] {
        let a = measure(|| Models::parse(raw).unwrap());
        let b = measure(|| Models::parse_with_catalog(raw).unwrap());
        println!("{label}: parse {:?} ; parse_with_catalog {:?}", a, b);
    }
}
