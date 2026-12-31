use opencode_store::MessageKey;
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Part {
    Text(usize),
    Reasoning(usize),
    Tool(usize),
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum RowKey {
    Message(MessageKey),
    Part(MessageKey, Part),
    Footer(MessageKey),
    TurnUsage(MessageKey),
    Group(grouping::GroupId),
    /// A queued compaction, by a hash of its inbox ID.
    CompactionQueued(u64),
}
mod grouping {
use super::*;
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Kind {
    Activity,
    Reasoning,
    Exploration,
    Instructions,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct GroupId {
    pub message: MessageKey,
    pub part: Option<Part>,
    pub kind: Kind,
    pub level: usize,
}
}
