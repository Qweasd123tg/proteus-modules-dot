#![forbid(unsafe_code)]

// Standalone seam sketch. Nothing imports this file into Proteus.
// The trusted presentation producer owns the one point and its concrete DTO.
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub struct PointKey {
    pub owner: &'static str,
    pub name: &'static str,
    pub version: u16,
}

pub const READY_COUNTS: PointKey = PointKey {
    owner: "presentation",
    name: "ready_counts",
    version: 1,
};

#[derive(Debug, PartialEq, Eq)]
pub struct ReadyCounts {
    pub visible: usize,
    pub cached: usize,
}

pub struct Subscription<'a> {
    pub point: PointKey,
    pub observe: &'a dyn Fn(&ReadyCounts),
}

#[derive(Debug, PartialEq, Eq)]
pub enum BindError {
    WrongPoint(PointKey),
}

pub struct ReadyObservers<'a> {
    ordered: &'a [Subscription<'a>],
}

impl<'a> ReadyObservers<'a> {
    pub fn bind(ordered: &'a [Subscription<'a>]) -> Result<Self, BindError> {
        // Bind the complete list, or none of it. A descriptor selects the
        // known point; it cannot register a point, method, or capability.
        if let Some(wrong) = ordered.iter().find(|item| item.point != READY_COUNTS) {
            return Err(BindError::WrongPoint(wrong.point));
        }
        Ok(Self { ordered })
    }

    pub fn publish_counts(&self, build: impl FnOnce() -> ReadyCounts) {
        if self.ordered.is_empty() {
            return;
        }
        let input = build();
        for item in self.ordered {
            (item.observe)(&input);
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
struct Display {
    visible: usize,
}

fn present(rows: &[bool], observers: &ReadyObservers<'_>) -> Display {
    let display = Display {
        visible: rows.len(),
    };
    observers.publish_counts(|| ReadyCounts {
        visible: display.visible,
        cached: rows.iter().filter(|&&cached| cached).count(),
    });
    display
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::{Cell, RefCell};

    #[test]
    fn no_subscribers_does_not_construct_counts() {
        let observers = ReadyObservers::bind(&[]).unwrap();
        observers.publish_counts(|| panic!("unused payload must stay lazy"));
        assert_eq!(present(&[true, false], &observers), Display { visible: 2 });
    }

    #[test]
    fn wrong_owner_id_or_version_rejects_the_whole_binding() {
        let calls = Cell::new(0);
        let observe = |_: &ReadyCounts| calls.set(calls.get() + 1);
        for point in [
            PointKey {
                owner: "other",
                ..READY_COUNTS
            },
            PointKey {
                name: "other",
                ..READY_COUNTS
            },
            PointKey {
                version: 2,
                ..READY_COUNTS
            },
        ] {
            let entries = [
                Subscription {
                    point: READY_COUNTS,
                    observe: &observe,
                },
                Subscription {
                    point,
                    observe: &observe,
                },
            ];
            assert_eq!(
                ReadyObservers::bind(&entries).err(),
                Some(BindError::WrongPoint(point))
            );
        }
        assert_eq!(calls.get(), 0);
    }

    #[test]
    fn configured_order_borrows_the_same_payload_built_once() {
        let calls = RefCell::new(Vec::new());
        let build_count = Cell::new(0);
        let z = |counts: &ReadyCounts| {
            calls.borrow_mut().push((
                "z",
                counts.visible,
                counts.cached,
                std::ptr::from_ref(counts),
            ))
        };
        let a = |counts: &ReadyCounts| {
            calls.borrow_mut().push((
                "a",
                counts.visible,
                counts.cached,
                std::ptr::from_ref(counts),
            ))
        };
        let entries = [
            Subscription {
                point: READY_COUNTS,
                observe: &z,
            },
            Subscription {
                point: READY_COUNTS,
                observe: &a,
            },
        ];
        let observers = ReadyObservers::bind(&entries).unwrap();
        observers.publish_counts(|| {
            build_count.set(build_count.get() + 1);
            ReadyCounts {
                visible: 3,
                cached: 2,
            }
        });
        assert_eq!(build_count.get(), 1);
        let calls = calls.borrow();
        assert_eq!((calls[0].0, calls[0].1, calls[0].2), ("z", 3, 2));
        assert_eq!((calls[1].0, calls[1].1, calls[1].2), ("a", 3, 2));
        assert_eq!(calls.len(), 2);
        assert_eq!(calls[0].3, calls[1].3);
    }

    #[test]
    fn observer_selection_does_not_change_display() {
        let seen = Cell::new(None);
        let observer = |counts: &ReadyCounts| seen.set(Some((counts.visible, counts.cached)));
        let entries = [Subscription {
            point: READY_COUNTS,
            observe: &observer,
        }];
        let with = ReadyObservers::bind(&entries).unwrap();
        let without = ReadyObservers::bind(&[]).unwrap();
        let rows = [false, true, true, false];
        assert_eq!(present(&rows, &with), present(&rows, &without));
        assert_eq!(seen.get(), Some((4, 2)));
    }
}
