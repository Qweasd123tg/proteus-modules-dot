#[cfg(test)]
mod held_root_oracle {
    use super::*;

    #[test]
    fn interleaved_roots_have_independent_weak_lifetimes() {
        for order in [false, true] {
            for a in [r#"<svg width="26" height="8"/>"#, r#"<svg viewBox="0 0 40 18"/>"#] {
                for b in [r#"<svg width="27" height="8"/>"#, r#"<svg viewBox="0 0 41 18"/>"#] {
                    for n in [1, 4, 8, 16] {
                        let mut vis = Visualizations::default();
                        let (demo, svg_a) = if order {
                            let svg = vis.svg(a).unwrap();
                            (vis.preview().unwrap(), svg)
                        } else {
                            (vis.preview().unwrap(), vis.svg(a).unwrap())
                        };
                        for _ in 0..n {
                            assert!(Arc::ptr_eq(&demo, &vis.preview().unwrap()));
                            assert!(Arc::ptr_eq(&svg_a, &vis.svg(a).unwrap()));
                            assert!(vis.svg("   ").is_err());
                            assert!(Arc::ptr_eq(&svg_a, &vis.svg(a).unwrap()));
                            assert_eq!(Arc::strong_count(&demo), 1);
                            assert_eq!(Arc::strong_count(&svg_a), 1);
                        }
                        let h_demo = Arc::downgrade(&demo);
                        let h_a = Arc::downgrade(&svg_a);
                        let svg_b = vis.svg(b).unwrap();
                        assert_ne!(*svg_a, *svg_b);
                        assert!(Arc::ptr_eq(&demo, &vis.preview().unwrap()));
                        assert!(Arc::ptr_eq(&svg_b, &vis.svg(b).unwrap()));
                        drop(demo);
                        assert!(h_demo.upgrade().is_none() && vis.preview.upgrade().is_none());
                        assert!(Arc::ptr_eq(&svg_b, &vis.svg(b).unwrap()));
                        drop(svg_b);
                        assert!(vis.last_svg.upgrade().is_none());
                        assert!(h_a.upgrade().is_some());
                        let svg_c = vis.svg(a).unwrap();
                        assert_eq!(*svg_a, *svg_c);
                        assert!(!Arc::ptr_eq(&svg_a, &svg_c));
                        drop(svg_a);
                        assert!(h_a.upgrade().is_none());
                        let demo_again = vis.preview().unwrap();
                        assert!(Arc::ptr_eq(&demo_again, &vis.preview().unwrap()));
                        assert!(Arc::ptr_eq(&svg_c, &vis.svg(a).unwrap()));
                    }
                }
            }
        }
    }
}
