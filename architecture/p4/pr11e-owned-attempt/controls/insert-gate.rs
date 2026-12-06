        #[cfg(proteus_fixture_tx_crash)]
        if std::env::var("PROTEUS_FIXTURE_CRASH_GATE").as_deref() == Ok("after_insert") {
            use std::io::{Read, Write};
            let inserted_bytes: i64 = tx.query_row(
                "SELECT length(payload) FROM journal WHERE sequence=?1 AND record_id=?2",
                params![i64::try_from(sequence)?, &key],
                |row| row.get(0),
            )?;
            let pinned = read_head(&tx, &self.binding)?;
            ensure!(!tx.is_autocommit() && pinned == head && inserted_bytes == i64::try_from(bytes.len())?,
                    "fixture did not reach between insert and head CAS");
            let mut stdout = std::io::stdout().lock();
            writeln!(stdout,
                "{{\"gate\":\"after_insert\",\"sequence\":{},\"history_revision\":{},\"inserted_sequence\":{},\"inserted_payload_bytes\":{},\"pid\":{}}}",
                pinned.sequence, pinned.history_revision, sequence, inserted_bytes, std::process::id()
            )?;
            stdout.flush()?;
            drop(stdout);
            let mut release = [0_u8];
            std::io::stdin().lock().read_exact(&mut release)?;
            ensure!(release == [b'y'], "fixture could not release insert gate");
        }
