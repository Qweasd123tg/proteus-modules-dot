#[cfg(test)]
#[test]
fn sampling_visibility_is_released_for_static_rebind_without_siblings() {
    for surface in [Surface::Page, Surface::Preview] {
        let mut tps = Tps::default();
        let mut host = Host::default();
        host.session = Some("/fixture".into());
        tps.sampling_visible = true;
        assert!(tps.poll().is_some());
        tps.render(&mut host, "slot", surface, None).unwrap();
        assert!(!tps.sampling_visible, "static view owns no recurring wake");
        assert_eq!(tps.poll(), None);
    }
}
