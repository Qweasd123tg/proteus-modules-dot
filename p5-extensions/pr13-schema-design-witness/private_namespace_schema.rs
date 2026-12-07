//! Standalone PR13 witness for one private configuration namespace.
//! Not linked into Proteus. Fixture inputs stand in for verified host binding
//! and a coherent snapshot; this file does not implement either service.
#![cfg(test)]

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Workspace(u128);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Implementation(&'static str);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Schema(&'static str);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct PrivateNamespace {
    workspace: Workspace,
    owner: Implementation,
    schema: Schema,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Revision(u64);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct SchemaGeneration(u64);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Version {
    V1,
    V2,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum DisplayPreferences {
    V1 { columns: u16 },
    V2 { columns: u16, wrap: bool },
}

impl DisplayPreferences {
    fn version(self) -> Version {
        match self {
            Self::V1 { .. } => Version::V1,
            Self::V2 { .. } => Version::V2,
        }
    }
}

// In the real host this input must come from an admitted private binding, not
// from a caller-supplied owner/workspace string or a storage path.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct AdmittedBinding {
    namespace: PrivateNamespace,
    version: Version,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ReadFence {
    binding: AdmittedBinding,
    generation: SchemaGeneration,
}

struct ReadHandle(ReadFence);

struct Snapshot {
    fence: ReadFence,
    revision: Revision,
    preferences: DisplayPreferences,
}

impl Snapshot {
    fn fixture(
        namespace: PrivateNamespace,
        generation: SchemaGeneration,
        revision: Revision,
        preferences: DisplayPreferences,
    ) -> Self {
        Self {
            fence: ReadFence {
                binding: AdmittedBinding {
                    namespace,
                    version: preferences.version(),
                },
                generation,
            },
            revision,
            preferences,
        }
    }

    fn bind(&self, admitted: AdmittedBinding) -> Option<ReadHandle> {
        (self.fence.binding == admitted).then_some(ReadHandle(self.fence))
    }

    fn read(&self, handle: &ReadHandle) -> Option<(Revision, DisplayPreferences)> {
        (self.fence == handle.0).then(|| (self.revision, self.preferences))
    }
}

const PRIVATE: PrivateNamespace = PrivateNamespace {
    workspace: Workspace(1),
    owner: Implementation("outline"),
    schema: Schema("display-preferences"),
};

const V1: DisplayPreferences = DisplayPreferences::V1 { columns: 80 };
const V2: DisplayPreferences = DisplayPreferences::V2 {
    columns: 80,
    wrap: true,
};

fn admitted(version: Version) -> AdmittedBinding {
    AdmittedBinding {
        namespace: PRIVATE,
        version,
    }
}

#[test]
fn ordinary_revision_does_not_invalidate_current_handle() {
    let first = Snapshot::fixture(PRIVATE, SchemaGeneration(4), Revision(20), V1);
    let handle = first.bind(admitted(Version::V1)).unwrap();
    let edit = DisplayPreferences::V1 { columns: 100 };
    let updated = Snapshot::fixture(PRIVATE, SchemaGeneration(4), Revision(21), edit);
    assert_eq!(first.read(&handle), Some((Revision(20), V1)));
    assert_eq!(updated.read(&handle), Some((Revision(21), edit)));
}

#[test]
fn migration_fences_earlier_reads_and_requires_new_schema_binding() {
    let first = Snapshot::fixture(PRIVATE, SchemaGeneration(4), Revision(20), V1);
    let stale = first.bind(admitted(Version::V1)).unwrap();
    let migrated = Snapshot::fixture(PRIVATE, SchemaGeneration(5), Revision(21), V2);
    assert_eq!(migrated.read(&stale), None);
    assert!(migrated.bind(admitted(Version::V1)).is_none());
    let rebound = migrated.bind(admitted(Version::V2)).unwrap();
    assert_eq!(migrated.read(&rebound), Some((Revision(21), V2)));
}

#[test]
fn matching_version_again_is_not_matching_generation() {
    let first = Snapshot::fixture(PRIVATE, SchemaGeneration(4), Revision(20), V1);
    let stale = first.bind(admitted(Version::V1)).unwrap();
    let recreated = Snapshot::fixture(PRIVATE, SchemaGeneration(6), Revision(22), V1);
    assert_eq!(recreated.read(&stale), None);
    let rebound = recreated.bind(admitted(Version::V1)).unwrap();
    assert_eq!(recreated.read(&rebound), Some((Revision(22), V1)));
}

#[test]
fn different_owner_scope_or_schema_cannot_bind_or_read() {
    let first = Snapshot::fixture(PRIVATE, SchemaGeneration(4), Revision(20), V1);
    let handle = first.bind(admitted(Version::V1)).unwrap();
    let foreign_namespaces = [
        PrivateNamespace {
            owner: Implementation("replacement-outline"),
            ..PRIVATE
        },
        PrivateNamespace {
            workspace: Workspace(2),
            ..PRIVATE
        },
        PrivateNamespace {
            schema: Schema("layout-preferences"),
            ..PRIVATE
        },
    ];
    for namespace in foreign_namespaces {
        assert!(
            first
                .bind(AdmittedBinding {
                    namespace,
                    version: Version::V1,
                })
                .is_none()
        );
        let foreign = Snapshot::fixture(namespace, SchemaGeneration(4), Revision(20), V1);
        assert_eq!(foreign.read(&handle), None);
    }
}
