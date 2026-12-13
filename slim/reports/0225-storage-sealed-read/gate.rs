// Append to storage/record-store/src/lib.rs in disposable test sources only.
// Synthetic bodies exercise real physical I/O and lease changes, not the worker's domain codec.
#[cfg(all(unix, test, feature = "sealed-jsonl"))]
mod arch61 {
    use crate::{
        ExistingSlotLock, SlotWriterLease,
        sealed_jsonl::{FrameView, RecordFile, SealBinding, SealedLayout},
    };
    use anyhow::{Result, bail};
    use ring::digest;
    use std::{fs, path::Path};
    use uuid::Uuid;

    fn key(seq: u64) -> Uuid {
        Uuid::from_u128(256 + u128::from(seq))
    }

    fn body(seq: u64) -> Vec<u8> {
        format!(
            r#"{{"n":{seq},"text":"{}"}}"#,
            "я".repeat((seq % 7 * 71) as usize)
        )
        .into_bytes()
    }

    fn check(frame: FrameView<'_>) -> Result<()> {
        assert_eq!(frame.key, key(frame.sequence));
        assert_eq!(frame.body, body(frame.sequence).as_slice());
        Ok(())
    }

    fn verify(file: &mut RecordFile, n: u64) -> Result<()> {
        assert_eq!(file.head(), n);
        let absent: Option<(u64, ())> =
            file.find_with(key(n + 1), |_| panic!("decoder ran on miss"))?;
        assert!(absent.is_none());
        let mut seen = 0;
        let head = file.visit_verified(|frame| {
            seen += 1;
            assert_eq!(frame.sequence, seen);
            check(frame)
        })?;
        assert_eq!((head, seen), (n, n));
        for seq in (1..=n).rev() {
            assert_eq!(file.find_with(key(seq), check)?, Some((seq, ())));
        }
        Ok(())
    }

    fn retired(file: &mut RecordFile) {
        let decoded: Result<Option<(u64, ())>> =
            file.find_with(key(1), |_| panic!("read after fault"));
        assert_eq!(
            decoded.unwrap_err().to_string(),
            "unusable RecordStore handle"
        );
        assert_eq!(
            file.visit_verified(|_| panic!("visit after fault"))
                .unwrap_err()
                .to_string(),
            "unusable RecordStore handle"
        );
        assert_eq!(
            file.refresh_read_snapshot().unwrap_err().to_string(),
            "unusable RecordStore read snapshot"
        );
    }

    fn image(path: &Path, len: usize, expected: &str) -> Result<()> {
        let bytes = fs::read(path.join("records.jsonl"))?;
        assert_eq!(bytes.len(), len);
        let raw = digest::digest(&digest::SHA256, &bytes);
        let hex: String = raw.as_ref().iter().map(|x| format!("{x:02x}")).collect();
        assert_eq!(hex, expected);
        Ok(())
    }

    // Whole-file SHA-256 and length from oracle.py, including header and all LF frames.
    #[rustfmt::skip]
    const FILES: &[(&str, u64, u64, usize, &str)] = &[
        ("jsonl-aggregate/v1", 4096, 0, 377, "8226f164b9d6b0d5aa1330a4658d4f6a5f0b9945b7dc6885f5689e47b3b6af98"),
        ("jsonl-aggregate/v1", 4096, 1, 600, "492da64b8114e4a874c4dc8f7618afff10609e84cdf134abfb56a739201d27b5"),
        ("jsonl-aggregate/v1", 4096, 2, 965, "26adc73e8b58cda638b044b789ed40b87f839dd167ebb1b606b540e65f5708dc"),
        ("jsonl-aggregate/v1", 4096, 9, 4514, "c9e162a273362a385b143ddec8fc2db696f46112ba5e5a0a87fec9aedf985762"),
        ("jsonl-aggregate/v1", 4096, 10, 5023, "76eccdc0dd1880b5c3c2d74885a1ed9e334a569c667b4f1b84b014f6175d24db"),
        ("jsonl-aggregate/v1", 4096, 19, 10030, "9bb28dadedf5ec2277ea7f61bf277c92f6178d22d5585086286698e652e2421e"),
        ("jsonl-aggregate/v1", 4096, 64, 32651, "8be532e6bee17b584243c6fad4de35fbc86a0b5066765fff30e02b2c35008984"),
        ("jsonl-execution-log/v1", 2, 0, 381, "6d201785ed2cde44c4cb19a6412c37592129ab96dcb5f33f1e2ae74790742d5e"),
        ("jsonl-execution-log/v1", 2, 1, 604, "7c9b8ff936ea86416f9d0ca70053faf46961135a1506462c40b9f0188a882814"),
        ("jsonl-execution-log/v1", 2, 2, 969, "cd37b1e21866f0c7c0d90eecda6f65d951031c8e17dd8b0963b8974e55258326"),
    ];

    #[test]
    fn real_leases_frozen_visibility_cold_lookup_and_error_retirement() -> Result<()> {
        for &(format, cap, n, len, expected) in FILES {
            let root = tempfile::tempdir()?;
            let slot = root.path().join("slot");
            let id = SealBinding {
                scope: Uuid::from_u128(1),
                log_id: Uuid::from_u128(2),
                incarnation: Uuid::from_u128(3),
                layout: SealedLayout::new(format, "records.jsonl", cap, 1280),
            };
            let cut = n / 2;
            {
                let _lease = SlotWriterLease::acquire_slot(&slot)?;
                fs::create_dir(&slot)?;
                let mut writer = RecordFile::create(&slot, &id)?;
                // Rejected pre-write validation is not a read failure.
                let err = writer
                    .append(key(1), &body(1), |_, _| bail!("reject before write"))
                    .unwrap_err();
                assert_eq!(err.to_string(), "reject before write");
                verify(&mut writer, 0)?;
                for seq in 1..=cut {
                    writer.append(key(seq), &body(seq), |_, prev| {
                        assert_eq!(prev, seq - 1);
                        Ok(())
                    })?;
                }
                verify(&mut writer, cut)?;
            }
            let mut pinned = {
                let _lease = ExistingSlotLock::take(&slot, false)?;
                let mut reader = RecordFile::reopen(&slot, &id, false, check)?;
                reader.refresh_read_snapshot()?;
                verify(&mut reader, cut)?;
                reader
            };
            {
                let _lease = ExistingSlotLock::take(&slot, true)?;
                let mut writer = RecordFile::reopen(&slot, &id, true, check)?;
                for seq in cut + 1..=n {
                    writer.append(key(seq), &body(seq), |_, prev| {
                        assert_eq!(prev, seq - 1);
                        Ok(())
                    })?;
                }
                verify(&mut writer, n)?;
                image(&slot, len, expected)?;
                // Refresh is expressly read-only. Its error must invalidate the handle.
                assert_eq!(
                    writer.refresh_read_snapshot().unwrap_err().to_string(),
                    "unusable RecordStore read snapshot"
                );
                retired(&mut writer);
            }
            let _lease = ExistingSlotLock::take(&slot, false)?;
            // Physical owner may adopt new rows. The caller still owns its old logical cut.
            assert_eq!(pinned.head(), cut);
            pinned.refresh_read_snapshot()?;
            verify(&mut pinned, n)?;
            pinned.refresh_read_snapshot()?;
            verify(&mut pinned, n)?;
            drop(pinned);
            if n > 0 {
                for stop in 1..=n {
                    let mut reader = RecordFile::reopen(&slot, &id, false, check)?;
                    let mut seen = Vec::new();
                    let err = reader
                        .visit_verified(|row| {
                            seen.push(row.sequence);
                            if row.sequence == stop {
                                bail!("visit refused {stop}");
                            }
                            check(row)
                        })
                        .unwrap_err();
                    assert_eq!(seen, (1..=stop).collect::<Vec<u64>>());
                    assert_eq!(err.to_string(), format!("visit refused {stop}"));
                    retired(&mut reader);
                    let mut reader = RecordFile::reopen(&slot, &id, false, check)?;
                    let found: Result<Option<(u64, ())>> = reader.find_with(key(stop), |row| {
                        assert_eq!(row.sequence, stop);
                        bail!("decode refused {stop}")
                    });
                    assert_eq!(
                        found.unwrap_err().to_string(),
                        format!("decode refused {stop}")
                    );
                    retired(&mut reader);
                }
            }
            let mut fresh = RecordFile::reopen(&slot, &id, false, check)?;
            verify(&mut fresh, n)?;
            image(&slot, len, expected)?;
        }
        Ok(())
    }
}
