#[derive(Clone, Debug, PartialEq, Eq)]
struct Key {
    connection: u64,
    dir: PathBuf,
    id: String,
    edge: u32,
}

enum Stored {
    Loading,
    Waiting,
    Ready(Weak<cache::Bitmap>),
    Failed(SharedString),
}

struct Slot {
    // Retained elements and their scene leases share the immutable view key.
    key: Rc<Key>,
    ticket: u64,
    owner: Arc<()>,
    /// A reconnect permits one retry if this pre-existing attempt fails.
    rearm_on_failure: bool,
    state: Stored,
}

impl Slot {
    fn matches(&self, key: &Key, ticket: u64) -> bool {
        self.key.as_ref() == key && self.ticket == ticket && matches!(self.state, Stored::Loading)
    }

    /// Another view may have published this exact preview while we waited for a worker.
    fn use_cached(&mut self, cache: &mut cache::Cache) -> bool {
        let Some(bitmap) = cache.get(&self.key, &self.owner) else {
            return false;
        };
        self.complete(Ok(Arc::downgrade(&bitmap)));
        true
    }

    /// Called only after the completion's key/ticket/Loading check.
    fn complete(&mut self, result: std::result::Result<Weak<cache::Bitmap>, SharedString>) {
        let rearm = std::mem::take(&mut self.rearm_on_failure);
        self.state = match result {
            Ok(bitmap) => Stored::Ready(bitmap),
            Err(_) if rearm => Stored::Waiting,
            Err(reason) => Stored::Failed(reason),
        };
    }
}

