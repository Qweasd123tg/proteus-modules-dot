/* Fixture appended only in the temporary SDK. No server, socket or HTTP request.
Feed one valid completion just above the channel, before production tick(). */
impl Host {
    #[doc(hidden)]
    pub fn arch51_seed(&mut self, query: &[(&str, &str)], raw: Value) {
        assert!(self.server.is_none());
        self.deferred_http = true;
        let key = ReadKey {
            revision: None,
            inspector: false,
            session: self.session.clone(),
            workspace: self.workspace.clone(),
            path: "/workspace/log".into(),
            query: query
                .iter()
                .map(|(k, v)| ((*k).into(), (*v).into()))
                .collect(),
        };
        let (tx, response) = mpsc::sync_channel(1);
        let pending = Transfer {
            response,
            discarded: Arc::new(AtomicBool::new(false)),
        };
        assert!(
            self.http_reads
                .get_mut()
                .requests
                .insert(key, ReadEntry::Pending(pending, Wake::default()))
                .is_none()
        );
        let err = self
            .deferred_shared_api("/workspace/log", query)
            .unwrap_err();
        assert!(err.is::<HttpPending>());
        let bytes = serde_json::to_vec(&raw).unwrap().len();
        tx.send(Ok((raw, bytes))).unwrap();
        assert!(self.http_reads.get_mut().tick(|_, _| true));
        let mut check = self.deferred_shared_api("/workspace/log", query).unwrap();
        assert_eq!(Arc::strong_count(&check), 2);
        assert_eq!(Arc::weak_count(&check), 0);
        assert!(Arc::get_mut(&mut check).is_none());
        drop(check);
    }
}
