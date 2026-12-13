// Local test-only helper appended inside sdk/src/host/background_http.rs.
impl Host {
    pub fn arch65_message(&mut self, extension: &mut dyn crate::Extension, message: Value) {
        assert!(self.server.is_none());
        self.deferred_http = true;
        self.handle(extension, message).unwrap();
    }
    pub fn arch65_seed(
        &mut self,
        path: &str,
        query: &[(&str, &str)],
        revision: Option<&str>,
        status: u16,
        result: Value,
    ) {
        assert!(self.server.is_none());
        let key = ReadKey {
            revision: revision.map(Into::into),
            inspector: false,
            session: self.session.clone(),
            workspace: self.workspace.clone(),
            path: path.to_owned(),
            query: query
                .iter()
                .map(|(k, v)| (k.to_string(), v.to_string()))
                .collect(),
        };
        let entry = if status == 0 {
            // Dormant receiver for HttpPending. No thread and no live network.
            let (_tx, response) = mpsc::sync_channel(1);
            ReadEntry::Pending(
                ReadTransfer {
                    response,
                    discarded: Arc::new(AtomicBool::new(false)),
                },
                Wake::default(),
            )
        } else {
            let bytes = serde_json::to_vec(&result).unwrap().len();
            let result = if status == 200 {
                Ok(Arc::new(result))
            } else {
                Err(ApiError {
                    status,
                    message: result.as_str().unwrap().into(),
                }
                .into())
            };
            ReadEntry::Cached {
                deadline: Instant::now() + Duration::from_secs(120),
                bytes,
                result,
            }
        };
        self.http_reads.get_mut().requests.insert(key, entry);
    }
}
