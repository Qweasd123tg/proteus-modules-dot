# 0222 — Tag settings use the existing field-kind classifier

Desktop `784ffa11ba26cd473255d6d8e60df826ae03de1f`; candidate SHA-256 `cac6277c4c8e11100f32234c82b284b150b4d0f6c5f24007cc01d66870e1495c`. Settings, editor layout and tag suggestions share the existing FieldKind classification rather than reinterpreting the raw array/enum schema at four sites. No wire or view lifecycle changes. Product −19; tests +2; applies alongside #0217 in both orders.

Apply/reverse verified using 24 exact inputs. Headless Rust 1.95.0: 66/66 each side; 180 logical states and 1,440 suggestions lists matched. Exact conditions were exercised; GPUI and whole-app packaging were not run.
