use super::*;

fn installed_fixture() -> (tempfile::TempDir, std::path::PathBuf, Owner, Connection) {
    let temp = tempfile::tempdir().unwrap();
    let path = temp.path().join("private-state.sqlite");
    let owner = Owner {
        instance: "fixture-install".into(),
        export: Export {
            slot: "tool".into(),
            module: "fixture.counter".into(),
        },
        epoch: 1,
    };
    let mut installer = Connection::open(&path).unwrap();
    Store::install(&mut installer, &owner).unwrap();
    (temp, path, owner, installer)
}

const OP: &str = "00000000000000000000000000000001";
const OTHER: &str = "00000000000000000000000000000002";
const FAIL: &str = "00000000000000000000000000000003";

#[test]
fn revoked_epoch_cannot_allocate_or_replay_and_reopen_requires_new_lease() {
    let (_temp, path, owner, mut installer) = installed_fixture();
    let sibling = Export {
        module: "fixture.sibling".into(),
        ..owner.export.clone()
    };

    let mut old = Store::open_existing(&path).unwrap();
    assert!(matches!(
        old.issue(None, &owner.export),
        Err(Rejected::NoLease)
    ));
    let old_lease = old.issue(Some(&owner), &owner.export).unwrap();
    let initial = Bump {
        operation: OP,
        expected: 0,
        delta: 3,
    };
    assert_eq!(
        old.bump(Some(&old_lease), &owner.export, initial).unwrap(),
        Ack {
            revision: 1,
            value: 3
        }
    );

    let approved = rotate_epoch(&mut installer, &owner).unwrap();
    let valid = Bump {
        operation: OP,
        expected: 1,
        delta: 5,
    };
    let before = std::fs::read(&path).unwrap();
    let changes = old.db.total_changes();
    assert!(matches!(
        old.issue(Some(&owner), &owner.export),
        Err(Rejected::Revoked)
    ));
    for request in [
        initial,
        Bump {
            operation: OTHER,
            ..valid
        },
    ] {
        assert!(matches!(
            old.bump(Some(&old_lease), &owner.export, request),
            Err(Rejected::Revoked)
        ));
    }
    assert_eq!(old.db.total_changes(), changes);
    assert_eq!(std::fs::read(&path).unwrap(), before);

    let mut current = Store::open_existing(&path).unwrap();
    assert!(matches!(
        current.issue(Some(&approved), &sibling),
        Err(Rejected::WrongExport)
    ));
    let alien = Owner {
        instance: "different-install".into(),
        ..approved.clone()
    };
    assert!(matches!(
        current.issue(Some(&alien), &approved.export),
        Err(Rejected::Revoked)
    ));
    let lease = current.issue(Some(&approved), &approved.export).unwrap();
    assert!(matches!(
        current.bump(Some(&lease), &sibling, valid),
        Err(Rejected::WrongExport)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), before);

    // Test a real rollback if receipt insertion fails after the state CAS.
    current
        .db
        .execute_batch(
            "CREATE TEMP TRIGGER receipt_rollback_control BEFORE INSERT ON main.receipts
         WHEN NEW.op='00000000000000000000000000000003'
         BEGIN SELECT RAISE(ABORT, 'fixture receipt abort'); END;",
        )
        .unwrap();
    let error = current
        .bump(
            Some(&lease),
            &approved.export,
            Bump {
                operation: FAIL,
                ..valid
            },
        )
        .unwrap_err();
    assert!(matches!(error, Rejected::Sql(e) if e.to_string().contains("fixture receipt abort")));
    assert_eq!(std::fs::read(&path).unwrap(), before);

    let expected = Ack {
        revision: 2,
        value: 8,
    };
    assert_eq!(
        current.bump(Some(&lease), &approved.export, valid).unwrap(),
        expected
    );
    let after = std::fs::read(&path).unwrap();
    assert_eq!(
        current.bump(Some(&lease), &approved.export, valid).unwrap(),
        expected
    );
    assert!(matches!(
        current.bump(Some(&lease), &approved.export, Bump { delta: 1, ..valid }),
        Err(Rejected::OperationConflict)
    ));
    assert!(matches!(
        current.bump(
            Some(&lease),
            &approved.export,
            Bump {
                operation: OTHER,
                ..valid
            }
        ),
        Err(Rejected::RevisionConflictOrQuota)
    ));
    assert_eq!(std::fs::read(&path).unwrap(), after);
    drop((old, current, installer));

    let mut reopened = Store::open_existing(&path).unwrap();
    assert!(matches!(
        reopened.bump(Some(&lease), &approved.export, valid),
        Err(Rejected::WrongIssuer)
    ));
    assert!(matches!(
        reopened.issue(None, &approved.export),
        Err(Rejected::NoLease)
    ));
    let cold = reopened.issue(Some(&approved), &approved.export).unwrap();
    assert_eq!(
        reopened.bump(Some(&cold), &approved.export, valid).unwrap(),
        expected
    );
    let counts: (i64, i64) = reopened
        .db
        .query_row("SELECT count(*), max(revision) FROM receipts", [], |row| {
            Ok((row.get(0)?, row.get(1)?))
        })
        .unwrap();
    assert_eq!(counts, (2, 2));
    assert_eq!(std::fs::read(&path).unwrap(), after);
}

#[test]
fn receipt_history_stays_bounded_across_rotation() {
    let (_temp, path, owner, mut installer) = installed_fixture();
    let mut store = Store::open_existing(&path).unwrap();
    let lease = store.issue(Some(&owner), &owner.export).unwrap();
    for revision in 0..MAX_RECEIPTS {
        let op = format!("{revision:032x}");
        let request = Bump {
            operation: &op,
            expected: revision,
            delta: 1,
        };
        assert_eq!(
            store
                .bump(Some(&lease), &owner.export, request)
                .unwrap()
                .revision,
            revision + 1
        );
    }
    let approved = rotate_epoch(&mut installer, &owner).unwrap();
    let fresh = store.issue(Some(&approved), &approved.export).unwrap();
    assert!(matches!(
        store.bump(
            Some(&fresh),
            &approved.export,
            Bump {
                operation: OP,
                expected: MAX_RECEIPTS,
                delta: 1
            }
        ),
        Err(Rejected::RevisionConflictOrQuota)
    ));
    let receipts: i64 = store
        .db
        .query_row("SELECT count(*) FROM receipts", [], |row| row.get(0))
        .unwrap();
    assert_eq!(receipts, MAX_RECEIPTS);
}
