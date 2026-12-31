fn choose_anchor(
    mounted: &[RowKey],
    top: f64,
    mut rect: impl FnMut(&RowKey) -> Option<Rect>,
    mut content_y: impl FnMut() -> f64,
) -> Option<(RowKey, f64)> {
    let mut origin = None;
    let mut first = None;
    let mut anchor: Option<(RowKey, f64)> = None;
    for key in mounted {
        let inset = match key {
            RowKey::Message(_) => 0.0,
            RowKey::Part(..) | RowKey::Group(_) => 1.0,
            _ => continue,
        };
        let Some(rect) = rect(key).filter(|rect| rect.height > 0.0) else { continue };
        let y = rect.screen_y - *origin.get_or_insert_with(&mut content_y);
        let item = (*key, y - top);
        if item.1 <= inset && anchor.is_none_or(|anchor| item.1 > anchor.1) {
            anchor = Some(item);
        }
        first.get_or_insert(item);
    }
    anchor.or(first)
}

impl Fixture {
fn anchor_old(&self) -> Option<(RowKey, f64)> {
        let (_, top) = self.scroll.scroll_position();
        let mut first = None;
        let mut anchor: Option<(RowKey, f64)> = None;
        for key in self.model.borrow().mounted.iter() {
            let inset = match key {
                RowKey::Message(_) => 0.0,
                RowKey::Part(..) | RowKey::Group(_) => 1.0,
                _ => continue,
            };
            let Some(y) = self.row_y(key) else { continue };
            let item = (*key, y - top);
            if item.1 <= inset && anchor.is_none_or(|anchor| item.1 > anchor.1) {
                anchor = Some(item);
            }
            first.get_or_insert(item);
        }
        anchor.or(first)
    }
fn anchor_new(&self) -> Option<(RowKey, f64)> {
        let (_, top) = self.scroll.scroll_position();
        let model = self.model.borrow();
        // During a row reconciliation `mounted` can be empty while `rows` is mutably borrowed. As before, no
        // eligible key means no borrow of the rows at all. After the first one, the rect reads do not mutate it.
        let mut rows = None;
        choose_anchor(
            &model.mounted,
            top,
            |key| rows.get_or_insert_with(|| self.rows.borrow()).get(key).map(|row| row.wrapper.rect()),
            || self.scroll.content_view().rect().screen_y,
        )
    }
fn row_y(&self, key: &RowKey) -> Option<f64> {
        let rect = self.rows.borrow().get(key)?.wrapper.rect();
        (rect.height > 0.0).then(|| rect.screen_y - self.scroll.content_view().rect().screen_y)
    }
}

#[test]
fn saved_anchor_reuses_the_content_origin_without_reordering_candidates() {
        let group = RowKey::Group(grouping::GroupId {
            message: MessageKey(4),
            part: None,
            kind: grouping::Kind::Activity,
            level: 0,
        });
        let keys = [
            RowKey::Footer(MessageKey(0)),
            RowKey::TurnUsage(MessageKey(1)),
            RowKey::CompactionQueued(7),
            RowKey::Message(MessageKey(99)), // a mounted key not present in the row map
            RowKey::Part(MessageKey(0), Part::Text(0)), // zero height
            RowKey::Part(MessageKey(1), Part::Reasoning(0)), // NaN height
            RowKey::Message(MessageKey(2)),
            RowKey::Part(MessageKey(3), Part::Text(0)),
            group,
            RowKey::Message(MessageKey(5)),
            RowKey::Message(MessageKey(6)),
        ];
        let geometry = |key: &RowKey| {
            let (screen_y, height) = match key {
                RowKey::Message(MessageKey(99)) => return None,
                RowKey::Part(MessageKey(0), _) => (0.0, 0.0),
                RowKey::Part(MessageKey(1), _) => (0.0, f32::NAN),
                RowKey::Message(MessageKey(2)) => (10.0, 1.0),
                RowKey::Part(MessageKey(3), _) | RowKey::Group(_) => (11.0, 2.0),
                RowKey::Message(MessageKey(5)) => (-0.0, 1.0),
                RowKey::Message(MessageKey(6)) => (f64::NAN, 1.0),
                _ => (100.0, 1.0),
            };
            Some(Rect { screen_y, height, ..Rect::default() })
        };
        let bits = |result: Option<(RowKey, f64)>| result.map(|(key, y)| (key, y.to_bits()));
        // Reconciliation takes the mounted keys out while updating rows under a mutable borrow. Neither an empty
        // window nor one with only non-anchoring keys may even start a rows borrow.
        let rows = RefCell::new(HashMap::<RowKey, Rect>::new());
        let _reconciled = rows.borrow_mut();
        for mounted in [&keys[..0], &keys[..3]] {
            let mut borrowed = None;
            assert!(
                choose_anchor(
                    mounted,
                    0.0,
                    |key| borrowed.get_or_insert_with(|| rows.borrow()).get(key).copied(),
                    || panic!("no laid-out anchors"),
                )
                .is_none()
            );
        }
        let mut reversed = keys;
        reversed.reverse();
        for mounted in [&keys[..0], &keys[..3], &keys[..6], &keys[6..7], &keys[..], &reversed[..]] {
            for top in [f64::NEG_INFINITY, -0.0, 0.0, 5.0, 10.0, 11.0, f64::INFINITY, f64::NAN] {
                for origin in [f64::NEG_INFINITY, -0.0, 0.0, 10.0, f64::INFINITY, f64::NAN] {
                    let mut reference_reads = Vec::new();
                    let mut old_origins = 0;
                    let mut first = None;
                    let mut anchor: Option<(RowKey, f64)> = None;
                    for key in mounted {
                        let inset = match key {
                            RowKey::Message(_) => 0.0,
                            RowKey::Part(..) | RowKey::Group(_) => 1.0,
                            _ => continue,
                        };
                        reference_reads.push(*key);
                        let Some(rect) = geometry(key).filter(|rect| rect.height > 0.0) else { continue };
                        old_origins += 1;
                        let y = rect.screen_y - origin;
                        let item = (*key, y - top);
                        if item.1 <= inset && anchor.is_none_or(|anchor| item.1 > anchor.1) {
                            anchor = Some(item);
                        }
                        first.get_or_insert(item);
                    }
                    let expected = anchor.or(first);
                    let mut reads = Vec::new();
                    let mut origins = 0;
                    let actual = choose_anchor(
                        mounted,
                        top,
                        |key| {
                            reads.push(*key);
                            geometry(key)
                        },
                        || {
                            origins += 1;
                            origin
                        },
                    );
                    assert_eq!(bits(actual), bits(expected));
                    assert_eq!(reads, reference_reads);
                    assert_eq!(origins, usize::from(old_origins != 0));
                }
            }
        }
    }
