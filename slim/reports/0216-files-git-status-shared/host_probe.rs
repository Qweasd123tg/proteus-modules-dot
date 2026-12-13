// Only in a throwaway SDK. Seed the normal completion queue; no server/socket.
impl Host {
    #[doc(hidden)]
    pub fn arch57_begin(&mut self, endpoint: &str) -> mpsc::SyncSender<Result<(Value, usize)>> {
        assert!(self.server.is_none());
        self.deferred_http = true;
        let key = ReadKey {
            revision: None,
            inspector: false,
            session: self.session.clone(),
            workspace: self.workspace.clone(),
            path: endpoint.into(),
            query: Vec::new(),
        };
        let (tx, response) = mpsc::sync_channel(1);
        let pending = ReadTransfer {
            response,
            discarded: Arc::new(AtomicBool::new(false)),
        };
        let slot = ReadEntry::Pending(pending, Wake::default());
        assert!(
            self.http_reads
                .get_mut()
                .requests
                .insert(key, slot)
                .is_none()
        );
        tx
    }
    #[doc(hidden)]
    pub fn arch57_waiter(&self, endpoint: &str) -> bool {
        self.http_reads.borrow().requests.iter().any(|(key,entry)| {
            key.path==endpoint && matches!(entry,ReadEntry::Pending(_,w) if w.without_view.load(Ordering::Relaxed))
        })
    }
    #[doc(hidden)]
    pub fn arch57_finish(
        &mut self,
        tx: mpsc::SyncSender<Result<(Value, usize)>>,
        sent: std::result::Result<Value, (u16, &str)>,
    ) {
        let result = match sent {
            Ok(raw) => {
                let size = serde_json::to_vec(&raw).unwrap().len();
                Ok((raw, size))
            }
            Err((status, message)) => Err(ApiError {
                status,
                message: message.into(),
            }
            .into()),
        };
        tx.send(result).unwrap();
        assert!(self.http_reads.get_mut().tick(|_, _| true));
    }
}
