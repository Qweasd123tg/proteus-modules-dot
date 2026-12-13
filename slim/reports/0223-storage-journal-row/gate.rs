// Append this file ONLY to a disposable test copy of sqlite_conversation/tests.rs.
// The 32 literal digests below come from oracle.py, not the code under test.
#[test]
fn arch60_two_domains_physical_rows_and_receipts() -> Result<()> {
    fn id(seed: u64, index: u64) -> Uuid {
        Uuid::from_u128(((seed as u128 + 1) << 96) + 0x1020304050607080 + index as u128)
    }
    fn body(seed: u64, n: u64) -> Vec<u8> {
        let sizes = [1, 32, 8193, 16385];
        (0..sizes[(n - 1) as usize])
            .map(|j| (j * 73 + seed * 29 + n * 41) as u8)
            .collect()
    }
    fn actor(seed: u64, n: u64) -> AttemptOwner {
        AttemptOwner {
            opened_id: id(seed, 20 + n),
            execution_id: id(seed, 30 + n),
            terminal_operation_id: id(seed, 10 + n),
        }
    }
    let m = i64::MAX as u64;
    for canonical in [false, true] {
        for (seed, (base, hist)) in [
            (0, 0),
            (61_000, 4),
            ((1 << 41) + 1, (1 << 33) + 3),
            (m - 4, m - 2),
        ]
        .into_iter()
        .enumerate()
        {
            let seed = seed as u64;
            let root = private_root();
            let root = root.path();
            let b = ConversationBinding {
                scope: id(seed, 1),
                log_id: id(seed, 2),
                session_id: id(seed, 3),
                generation: id(seed, 4),
                base_history_revision: hist,
                base_seal_sha256: format!("{:064x}", seed + 5),
            };
            let expected = |n: u64| EXPECTED[canonical as usize * 16 + (seed * 4 + n - 1) as usize];
            let mut initial = SqliteConversationWriter::create(root, &b)?;
            if canonical {
                drop(initial);
                let mut w = reserve_canonical_genesis(root, &b, base)?;
                let rev = |n| canonical_revision(base + n, hist + (n + 1) / 2);
                for n in 1..=4 {
                    let bytes = body(seed, n);
                    let row = || CanonicalAppend {
                        record_id: id(seed, 10 + n),
                        previous: rev(n - 1),
                        current: rev(n),
                        body: &bytes,
                    };
                    let bad = CanonicalAppend {
                        current: rev(n - 1),
                        ..row()
                    };
                    assert_eq!(
                        w.append(bad).unwrap_err().to_string(),
                        "invalid canonical Conversation append"
                    );
                    let ack = w.append(row())?;
                    assert_eq!(ack.record_sha256, expected(n));
                    assert_eq!(
                        (ack.previous, ack.current, ack.record_id, ack.generation),
                        (rev(n - 1), rev(n), id(seed, 10 + n), b.generation)
                    );
                    assert_eq!(w.append(row())?, ack);
                    assert_eq!(
                        w.append(CanonicalAppend {
                            body: b"changed",
                            ..row()
                        })
                        .unwrap_err()
                        .to_string(),
                        "conflicting canonical Conversation operation retry"
                    );
                    assert_eq!(
                        w.append(CanonicalAppend {
                            record_id: id(seed, 40 + n),
                            ..row()
                        })
                        .unwrap_err()
                        .to_string(),
                        "stale canonical Conversation revision"
                    );
                }
                drop(w);
                let cold = CanonicalWriter::open(root, &b, base)?;
                assert_eq!(cold.head()?, rev(4));
                drop(cold);
            } else {
                let rev = |n| boundary(n, hist + (n + 1) / 2);
                for n in 1..=4 {
                    let who = actor(seed, n);
                    admit(&mut initial, who, rev(n - 1));
                    let bytes = body(seed, n);
                    let row = || request(who, rev(n - 1), rev(n).history_revision, &bytes);
                    assert_eq!(
                        initial
                            .finish_attempt(who, 1, row())
                            .unwrap_err()
                            .to_string(),
                        "stale Conversation terminal owner or fact boundary"
                    );
                    let ack = initial.finish_attempt(who, 0, row())?;
                    assert_eq!(ack.record_sha256, expected(n));
                    assert_eq!(
                        (ack.previous, ack.current, ack.operation_id, ack.generation),
                        (rev(n - 1), rev(n), id(seed, 10 + n), b.generation)
                    );
                    assert_eq!(initial.finish_attempt(who, 0, row())?, ack);
                    assert_eq!(
                        initial
                            .finish_attempt(
                                who,
                                0,
                                request(who, rev(n - 1), rev(n).history_revision, b"changed")
                            )
                            .unwrap_err()
                            .to_string(),
                        "conflicting Conversation operation retry"
                    );
                }
                drop(initial);
                let (r, bytes) = read_conversation_turn(root, &b, id(seed, 11))?.unwrap();
                assert_eq!(r.record_sha256, expected(1));
                assert_eq!(bytes, body(seed, 1));
            }
            let db = open_read_transaction(root, &b)?;
            assert_eq!(read_head(&db, &b)?, boundary(4, hist + 2));
            let mut stmt =
                db.prepare("SELECT sequence,record_id,payload FROM journal ORDER BY sequence")?;
            let mut rows = stmt.query([])?;
            for n in 1..=4 {
                let row = rows.next()?.unwrap();
                assert_eq!(row.get::<_, i64>(0)?, n as i64);
                assert_eq!(row.get::<_, String>(1)?, id(seed, 10 + n).to_string());
                let mut bytes = Vec::new();
                bytes.extend((hist + n / 2).to_be_bytes());
                bytes.extend((hist + (n + 1) / 2).to_be_bytes());
                for i in (0..64).step_by(2) {
                    bytes.push(u8::from_str_radix(&expected(n)[i..i + 2], 16)?);
                }
                bytes.extend(body(seed, n));
                assert_eq!(row.get::<_, Vec<u8>>(2)?, bytes);
            }
            assert!(rows.next()?.is_none());
        }
    }
    Ok(())
}
const EXPECTED: [&str; 32] = [
    "a526afabf817db657ac87158d92ea11289e3934766320a882be6d59fe151ce80",
    "792428b7283f7dbe8d7c37d7bbbd080b6f2c618f3d856a3e8834a07b803a54ba",
    "ada3d98df64fa546b9e32433e1052d4ce0e3c364fc8296094e62e2c5544bd150",
    "acd6479edbd6f1507eca36b895daece5d01283fe87e042a0178c88c504b68345",
    "7278da92635767977849ce86e5a3d0266a311950d03eaf0984467fe8a3e1c870",
    "db795d1b39a15f67f2c56090e8d7ba5c74fb8dcbd861e5e3343f3b17af82fed8",
    "518cfb31ba84e11653c882d3fa799539d0b0118eccee4cd15466bf7ebcb75fb2",
    "982509a948c5fe22bd050a076ea02bda055cb56c67095b637e646e83a66a038c",
    "5948b3da400252edd782a57d813ce14ae18a1ca80aff9bbad583e9c9aa45a361",
    "8f48f29bf91514e8287973b0bfeac44df559bf0401248618f4f2ae60be3a5464",
    "d36bc0050a54fd155fd1e7a206c22634fbf12b9d2cb12f587f35779c4e06dfd4",
    "0a885c6e9e954b7646e593d58e596bf6ea43ab5c03ecf4268e6584cf8ca5de36",
    "96b5a5cf47f9abf236a1d79325f6a4d3fcc246f23fc67b4661c3f81341f8e362",
    "fce0b99c5375780974be46e7f5c04982da7f11e21f6bf04f7bbb71a27b0ea1a8",
    "8b210ee6436fa25a5545b2664f6e7ec8934dba610c2d6d5d2841761e8c936a4e",
    "11978dad3fe7b1d43ed92ebcd7af66909f63531530012e0cc1bd747c44f7041e",
    "d6ce6166c37a324b5a27c3ca4a731ea11cae2d6ac8371182d572a7465dc8b6f7",
    "1256f3790609536aa3675fa07b8670ecd0d5ec43987826c4020375ccc08744ec",
    "b937960b64a2e74d1ace00f652d4953869afded52476dd81fee4d6835e84484e",
    "ea642699e9dc01c6491204b0e16b5793a5d4f1d80d4f86d1281cff0c802cc369",
    "ac46edce79bb1d1ffca78141ccebeff9f1e15971cebbb5f91a67a641faed826c",
    "b74f1787f766ff8bb0c6de450e6fb81af0fce404269d508e62a02ac1e88e4742",
    "426d34e1d61aaf16584888cb68d3133f81a70137e9d35773cf58cb1d6b6a401b",
    "055ffb50feae79f18eb0e1143676ef12de3688dc7325704bacdde156afc59daa",
    "07b2c5d2fa15478283cff1073a72f86726d6916bb4a838f9bfe39ffc6b53fef3",
    "cd2bab4d8a0f18a0273ee2dd5b97196e8bf9bc2579e52a9675c0dcce57047a03",
    "a178e23b797a71c0f08ec11f28f1452113a65095150cacf951f24674904d5f0a",
    "4e326ccf16475e8ae2de9c7edea12b50aaf2999ab9143337b1740dfa4ac84e9f",
    "25982012df50f82446f6c30ab11d162f08d5c7a5098a61b77c0dbf3b5118babb",
    "4bfc40a73b4cb53121329a33af1fc44526d253b642455411a3cc293cbffe5781",
    "ed2ded95a8b9eead5a432d2a9f6d436d959f23674ebfc45652e849276281e12d",
    "374b3dcb87973314181a98853b4d3cce877700e26527a02fed5b4a74c948b331",
];
