#[test]
fn arch144_export_owners() {
    use crate::standalone_operations::AGGREGATE_SLOT as AGG;
    use proteus_contracts::contracts::agent_coordination::SLOT as COORD;
    use std::io::Write;
    let root = tempfile::tempdir().unwrap();
    let profile = root.path().join("profile.json");
    let mut traces = std::io::BufWriter::new(
        std::fs::File::create(std::env::var_os("ARCH144_TRACE").unwrap()).unwrap(),
    );
    let mut counts = [0_usize; 6];
    let owners = |mask: usize| {
        ["a", "z"]
            .into_iter()
            .enumerate()
            .filter_map(|(i, k)| if mask & (1 << i) == 0 { None } else { Some(k) })
            .collect::<Vec<_>>()
    };
    let owner_names = |xs: &serde_json::Value| {
        xs.as_array()
            .unwrap()
            .iter()
            .map(|x| x[0].as_str().unwrap().to_owned())
            .collect::<Vec<_>>()
    };
    for id in ["spare", "Δ.one", "a/b"] {
        for bits in 0..256usize {
            let masks = [bits & 3, bits >> 2 & 3, bits >> 4 & 3, bits >> 6];
            let mut config = AppConfig::default();
            for (idx, key) in [(1, "z"), (0, "a"), (2, "never")] {
                let mut ex = json!({"tool":{(id):{}}, "MODEL":{(id):{}}});
                for (slot, mask) in ["model", "session_storage", COORD, AGG]
                    .into_iter()
                    .zip(masks)
                {
                    ex[slot] = json!({(format!("{id} ")): {}, (format!("!{id}")): {}});
                    if mask & (1 << idx) != 0 {
                        ex[slot][id] = json!({});
                    }
                }
                if bits == 255 {
                    for j in 0..128 {
                        ex["model"][format!("!filler-{j}")] = json!({});
                    }
                }
                config.components.insert(
                    key.to_owned(),
                    serde_json::from_value(
                        json!({"command":key,"exports":ex,"icon":"off","args":[idx.to_string()]}),
                    )
                    .unwrap(),
                );
            }
            config
                .module_config
                .entry("model".into())
                .or_default()
                .insert(id.into(), json!({"x":[bits,"value"]}));
            let route = serde_json::to_value(config.model_route_identity(id)).unwrap();
            assert_eq!(owner_names(&route[1]), owners(masks[0]));
            assert_eq!(route[0], json!({"x":[bits,"value"]}));
            config.modules.session_storage = None;
            assert!(
                crate::core::session_storage_binding(&config)
                    .unwrap()
                    .is_none()
            );
            config.modules.session_storage = Some(id.into());
            config
                .module_config
                .entry("session_storage".into())
                .or_default()
                .insert(id.into(), json!({"folder":"s"}));
            let binding = crate::core::session_storage_binding(&config)
                .unwrap()
                .unwrap();
            assert_eq!(owner_names(&binding["components"]), owners(masks[1]));
            assert_eq!(binding["config"], json!({"folder":"s"}));
            let mut invalid = config.clone();
            invalid
                .module_config
                .get_mut("session_storage")
                .unwrap()
                .insert(id.into(), json!("bad"));
            let invalid = crate::core::session_storage_binding(&invalid)
                .unwrap_err()
                .to_string();
            assert_eq!(
                invalid,
                format!("module_config.session_storage.{id} must be an object")
            );
            let mut validation = config.clone();
            validation.agent_control.coordinator = Some(id.into());
            let coord = validation
                .validate_semantics()
                .map_err(|e| format!("{e:#}"));
            assert_eq!(coord.is_ok(), masks[2] != 0, "{coord:?}");
            counts[usize::from(coord.is_err())] += 1;
            validation.agent_control.coordinator = None;
            validation.app_server.standalone_operations = Some(
                serde_json::from_value(json!({"root":"op","aggregate":{"component":id}})).unwrap(),
            );
            let agg = validation
                .validate_semantics()
                .map_err(|e| format!("{e:#}"));
            assert_eq!(agg.is_ok(), masks[3] != 0, "{agg:?}");
            counts[2 + usize::from(agg.is_err())] += 1;
            let original = serde_json::to_vec(&config).unwrap();
            std::fs::write(&profile, &original).unwrap();
            let result = remove(&mut config, &profile, &[id.into()]).map_err(|e| format!("{e:#}"));
            assert_eq!(result.is_ok(), masks[0].count_ones() == 1, "{result:?}");
            assert_eq!(std::fs::read(&profile).unwrap(), original);
            if let Ok(keys) = &result {
                assert_eq!(
                    keys.iter().map(String::as_str).collect::<Vec<_>>(),
                    owners(masks[0])
                );
                assert!(!config.module_config["model"].contains_key(id));
                assert!(
                    config
                        .components
                        .values()
                        .all(|c| c.export("model", id).is_none() && c.export("tool", id).is_some())
                );
            } else {
                assert_eq!(serde_json::to_vec(&config).unwrap(), original);
            }
            counts[4 + usize::from(result.is_err())] += 1;
            serde_json::to_writer(
                &mut traces,
                &(
                    id,
                    bits,
                    route,
                    binding,
                    invalid,
                    coord,
                    agg,
                    result,
                    &config.components,
                    &config.module_config,
                ),
            )
            .unwrap();
            writeln!(traces).unwrap();
        }
    }
    traces.flush().unwrap();
    assert_eq!(counts, [576, 192, 576, 192, 384, 384]);
    println!("ARCH144 {counts:?}");
}
