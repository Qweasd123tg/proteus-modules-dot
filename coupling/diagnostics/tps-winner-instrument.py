FIXTURE = '\n#[cfg(test)]\nstd::thread_local! {\n    static FIXTURE_MODEL_READS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };\n}\n\n#[cfg(test)]\n#[test]\nfn legacy_summary_ignores_model_metadata_of_already_older_requests() {\n    use proteus_extension::json;\n    FIXTURE_MODEL_READS.with(|reads| reads.set(0));\n    let model = Model {\n        provider: "fixture".into(),\n        name: "model".into(),\n    };\n    let requests: Vec<_> = (0..50_000)\n        .map(|time| {\n            json!({"origin":"direct","status":"completed",\n                "model":{"provider":"fixture","model":"model"},\n                "started_at_ms":time,"finished_at_ms":time+1000,\n                "usage":{"output_tokens":time}})\n        })\n        .collect();\n    let later = latest(json!({"requests":requests}), Some(&model))\n        .unwrap()\n        .unwrap();\n    assert_eq!((later.output, later.elapsed_ms), (49_999, 1_000));\n    assert_eq!(later.model, model);\n    assert_eq!(\n        FIXTURE_MODEL_READS.with(std::cell::Cell::get),\n        1,\n        "older requests should not read model metadata"\n    );\n}\n'
from pathlib import Path
path = Path("packages/tps/src/sample.rs")
s = path.read_text()
assert s.count('let model = request.at("model");') == 1 and 'FIXTURE_MODEL_READS' not in s
key = 'let model = request.at("model");'
s = s.replace(key, '#[cfg(test)]\n                FIXTURE_MODEL_READS.with(|reads| reads.set(reads.get() + 1));\n                '+key)
path.write_text(s+FIXTURE)
