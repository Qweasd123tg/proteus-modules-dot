pub mod schema;
pub mod skills;

use std::{collections::BTreeMap, hint::black_box, path::Path};
use super::{Snapshot, CategoryShape, EntryShape, SourceShape};

pub fn admission(root: &Path, trees: &BTreeMap<String, String>) -> anyhow::Result<()> {
    schema::validate_publish(root, "fixture", trees)
}

pub fn phase(root: &Path, published: &Path, trees: &BTreeMap<String, String>, both: bool)
    -> anyhow::Result<()> {
    admission(root, trees)?;
    if both {
        let catalog = schema::read(published, "fixture", trees)?;
        black_box(&catalog);
        drop(catalog);
    }
    Ok(())
}

pub fn snapshot(root: &Path, trees: &BTreeMap<String, String>) -> anyhow::Result<Snapshot> {
    let catalog = schema::read(root, "fixture", trees)?;
    let mut duplicate_problems = Vec::new();
    let mut entry_problems = Vec::new();
    for message in catalog.problems {
        if message.starts_with("Повторный id: ") {
            duplicate_problems.push(message);
        } else {
            entry_problems.push(message);
        }
    }
    // The original reader uses an unordered HashSet for duplicate-id notices.
    // Keep all other diagnostics in their original order.
    duplicate_problems.sort();
    Ok(Snapshot {
        root: catalog.root,
        revision: catalog.revision,
        title: catalog.title,
        categories: catalog.categories.into_iter().map(|c| CategoryShape {
            id: c.id, title: c.title,
        }).collect(),
        entries: catalog.entries.into_iter().map(|e| EntryShape {
            id: e.id,
            kind: match e.kind {
                schema::Kind::ProcessModule => "process_module",
                schema::Kind::ClientExtension => "client_extension",
                schema::Kind::AgentPlugin => "agent_plugin",
                schema::Kind::Skill => "skill",
                schema::Kind::McpServer => "mcp_server",
            },
            title: e.title, description: e.description, category: e.category,
            version: e.version, path: e.path,
            source: e.source.map(|s| SourceShape {
                path: s.path, build: s.build, artifact: s.artifact, requirements: s.requirements,
            }),
        }).collect(),
        entry_problems,
        duplicate_problems,
    })
}
