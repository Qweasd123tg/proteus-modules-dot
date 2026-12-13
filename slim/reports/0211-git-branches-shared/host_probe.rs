// Probe appended only to a temporary SDK, never to the published patch.
// No connections: the host is never given a server. Delivery starts immediately
// above the response channel; cache reads and branch projection use the real SDK.
impl Host {
    #[doc(hidden)]
    pub fn arch54_begin(&mut self) -> mpsc::SyncSender<Result<(Value, usize)>> {
        assert!(self.server.is_none());
        self.deferred_http = true;
        let key = ReadKey {
            revision: None,
            inspector: false,
            session: self.session.clone(),
            workspace: self.workspace.clone(),
            path: "/workspace/branches".into(),
            query: Vec::new(),
        };
        let (tx, response) = mpsc::sync_channel(1);
        let pending = ReadTransfer {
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
        tx
    }

    #[doc(hidden)]
    pub fn arch54_unscoped_waiter(&self) -> bool {
        self.http_reads.borrow().requests.values().any(|entry|
            matches!(entry,ReadEntry::Pending(_,w) if w.without_view.load(Ordering::Relaxed)))
    }

    #[doc(hidden)]
    pub fn arch54_finish(
        &mut self,
        tx: mpsc::SyncSender<Result<(Value, usize)>>,
        payload: Option<Value>,
    ) {
        let result = match payload {
            Some(raw) => {
                let size = serde_json::to_vec(&raw).unwrap().len();
                Ok((raw, size))
            }
            None => Err(ApiError {
                status: 503,
                message: "fixture retry".into(),
            }
            .into()),
        };
        tx.send(result).unwrap();
        assert!(self.http_reads.get_mut().tick(|_, _| true));
    }
}
