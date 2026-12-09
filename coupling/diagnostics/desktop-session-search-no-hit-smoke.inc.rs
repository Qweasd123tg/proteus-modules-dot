use super::*;
use std::path::PathBuf;

fn summary(id: &str, workspace: &str, title: &str) -> ConversationSummary {
    ConversationSummary {
        key: ChatKey::Proteus(PathBuf::from(id)),
        parent: None,
        workspace_path: PathBuf::from(workspace),
        preview: Some(title.into()),
        updated_at_ms: Some(0),
        proteus_session_id: None,
        message_count: 1,
        activity: None,
    }
}

#[test]
fn empty_search_then_matching_branch_preserves_ancestry_and_active_path() {
    let root = summary("/synthetic/root", "/synthetic/project-a", "Title One");
    let mut child = summary("/synthetic/child", "/synthetic/project-b", "Title Needle");
    child.parent = Some(root.key.clone());
    child.updated_at_ms = Some(9);
    let unrelated = summary("/synthetic/unrelated", "/synthetic/project-a", "Another");
    let archived = summary("/synthetic/archive", "/synthetic/project-b", "Archive Needle");
    let sessions = [root, child, unrelated, archived];
    let mut marks = SessionMarks::default();
    marks.set_archived(&sessions[3].key, true);

    for archive_open in [false, true] {
        let view = |search| View {
            archived: archive_open,
            search,
            active: Some(&sessions[1].key),
        };
        let none = marks.arrange(&sessions, &view("not in any synthetic title"));
        assert!(none.projects.is_empty());
        assert!(none.pinned.is_empty());
        assert!(none.archived.is_empty());
        assert_eq!(none.archived_count, 0);

        let hits = marks.arrange(&sessions, &view("  NEEDLE "));
        assert_eq!(hits.archived_count, 1);
        assert_eq!(hits.archived.len(), 1);
        assert_eq!(hits.archived[0].summary.key, sessions[3].key);
        let [project] = hits.projects.as_slice() else { panic!("expected one visible project") };
        assert_eq!(project.path, sessions[0].workspace_path);
        let [row] = project.rows.as_slice() else { panic!("expected one visible root") };
        assert_eq!(row.summary.key, sessions[0].key);
        assert!(row.on_active_path);
        let [hit] = row.children.as_slice() else { panic!("expected only matching child") };
        assert_eq!(hit.summary.key, sessions[1].key);
        assert!(hit.on_active_path);

        let cleared = marks.arrange(&sessions, &view(" \u{00a0} "));
        assert_eq!(cleared.projects[0].rows.len(), 2);
        assert_eq!(cleared.archived_count, 1);
        assert_eq!(cleared.archived.len(), usize::from(archive_open));
    }
}
