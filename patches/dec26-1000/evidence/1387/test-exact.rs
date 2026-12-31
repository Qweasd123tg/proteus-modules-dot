include!("extracted.rs");
#[test]
fn module_schema_iteration_preserves_first_catalog_owner_including_absent_schema() {
    for count in [4, 63, 64, 65, 1024] {
        let modules: Vec<_> = (0..count)
            .map(|index| ConfigBuilderModule {
                id: match index {
                    0 | 2 => "absent-first".into(),
                    1 | 3 => "present-first".into(),
                    _ => format!("module-{index}"),
                },
                config_schema: (index != 0 && index != 3).then(|| ModuleConfigSchema {
                    fields: vec![ConfigField::new(
                        &format!("field-{index}"),
                        "Parameter",
                        "",
                        ConfigValueSchema::text(),
                    )],
                }),
                ..Default::default()
            })
            .collect();
        let snapshot = ConfigBuilderSnapshot {
            model_modules: modules.clone(),
            hook_modules: modules,
            ..Default::default()
        };
        for (slot, modules) in [
            (MODEL_SLOT, &snapshot.model_modules),
            (HOOK_SLOT, &snapshot.hook_modules),
        ] {
            let resolved: Vec<_> = module_schemas(modules).collect();
            assert_eq!(resolved.len(), count);
            for ((module, schema), original) in resolved.into_iter().zip(modules) {
                assert!(std::ptr::eq(module, original));
                let expected = module_info(&snapshot, slot, &module.id).unwrap().schema;
                assert_eq!(
                    schema.map(std::ptr::from_ref),
                    expected.map(std::ptr::from_ref)
                );
            }
        }
    }
}
