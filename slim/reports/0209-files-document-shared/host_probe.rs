// Probe appended only to a temporary SDK, never to the published patch.
// No connections: the host is never given a server. Delivery starts immediately
// above the response channel; all cache access, view routing and frames are real.
impl Host {
    #[doc(hidden)]
    pub fn arch53_begin(
        &mut self,
        endpoint: &str,
        path: &str,
    ) -> mpsc::SyncSender<Result<(Value, usize)>> {
        assert!(self.server.is_none());
        self.deferred_http = true;
        let key = ReadKey {
            revision: None,
            inspector: false,
            session: self.session.clone(),
            workspace: self.workspace.clone(),
            path: endpoint.into(),
            query: vec![("path".into(), path.into())],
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
    pub fn arch53_unscoped_waiter(&self) -> bool {
        self.http_reads.borrow().requests.values().any(|entry|
            matches!(entry,ReadEntry::Pending(_,w) if w.without_view.load(Ordering::Relaxed)))
    }

    #[doc(hidden)]
    pub fn arch53_finish(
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

    #[doc(hidden)]
    pub fn arch53_message(&mut self, extension: &mut dyn crate::Extension, msg: Value) {
        assert!(self.server.is_none());
        self.deferred_http = true;
        self.handle(extension, msg).unwrap();
    }

    #[doc(hidden)]
    pub fn arch53_poll(&mut self, extension: &mut dyn crate::Extension, view: &str) {
        assert_eq!(self.surface(view), Some(crate::Surface::Document));
        self.poll_render = true;
        self.render_view(extension, view);
        self.poll_render = false;
    }

    #[doc(hidden)]
    pub fn arch53_body(&self, view: &str) -> std::sync::Weak<Value> {
        let Some(Some(super::Shown::Fill(fill))) = self.shown.get(view) else {
            panic!("not a mounted document: {view}")
        };
        Arc::downgrade(fill.children.last().unwrap())
    }
}
