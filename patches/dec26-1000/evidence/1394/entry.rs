#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Role {
    User,
    Assistant,
    Reasoning,
    System,
}

#[derive(Clone, Debug)]
pub struct Entry<Tool = Arc<AppTranscriptTool>, Child = Arc<AppTranscriptSubagent>> {
    /// Stable client identity, reused across snapshots for the same message.
    pub key: u64,
    pub message_id: Option<MessageId>,
    pub role: Role,
    pub text: Arc<str>,
    pub images: Vec<ImageRef>,
    /// Display windows share the frozen payload until a live event changes it.
    pub tool: Option<Tool>,
    pub subagent: Option<Child>,
    /// Completed turn summary supplied by the authoritative transcript.
    pub turn_metrics: Option<Arc<AppTurnMetrics>>,
    pub streaming: bool,
    /// Creation time in Unix milliseconds. Canonical history timestamps take
    /// precedence over provisional live/local event times.
    pub time: Option<i64>,
}

