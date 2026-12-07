//! Isolated host receipt reconciliation witness. Not linked into Proteus.
#![allow(dead_code)]

use std::num::NonZeroU64;

/// Data, not evidence of approval. It is safe to forge arbitrary values here.
#[derive(Copy, Clone, Debug, Eq, PartialEq)]
pub(crate) struct Receipt {
    pub scope: [u8; 16],
    pub installation: [u8; 16],
    pub export: [u8; 16],
    pub generation: NonZeroU64,
    pub launch_digest: [u8; 32],
}

pub(crate) mod admission {
    use super::Receipt;

    enum Current {
        Active(Receipt),
        Retired,
    }

    /// Must come from a committed, protected installation head, never AppConfig.
    /// No constructor is available outside this module. This lab has no issuer.
    pub(crate) struct SelectedInstall {
        current: Current,
    }

    /// Internal proof of reconciliation, borrowing the authoritative launch tuple.
    /// No wire representation and no constructor/property setters for callers.
    pub(crate) struct Binding<'authority> {
        active: &'authority Receipt,
    }

    impl Binding<'_> {
        /// The adapter would receive the exact verified identity, not its own lookup.
        pub(crate) fn launch_receipt(&self) -> &Receipt {
            self.active
        }
    }

    #[derive(Debug, Eq, PartialEq)]
    pub(crate) enum Rejected {
        Retired,
        Missing,
        Mismatch,
    }

    /// This is only the managed route. A claimed managed activation that fails
    /// reconciliation must not retry through the ordinary config route.
    pub(crate) fn reconcile<'authority>(
        selected: &'authority SelectedInstall,
        recorded: Option<&Receipt>,
    ) -> Result<Binding<'authority>, Rejected> {
        let Current::Active(current) = &selected.current else {
            return Err(Rejected::Retired);
        };
        if recorded.ok_or(Rejected::Missing)? != current {
            return Err(Rejected::Mismatch);
        }
        Ok(Binding { active: current })
    }

    #[cfg(test)]
    mod tests {
        use super::{Current, Rejected, SelectedInstall, reconcile};
        use crate::Receipt;
        use std::num::NonZeroU64;

        fn generation(n: u64) -> NonZeroU64 {
            NonZeroU64::new(n).unwrap()
        }

        fn receipt() -> Receipt {
            Receipt {
                scope: [1; 16],
                installation: [2; 16],
                export: [3; 16],
                generation: generation(2),
                launch_digest: [4; 32],
            }
        }

        fn selected(receipt: Receipt) -> SelectedInstall {
            // Test tuple on the authority side only. No runtime enrollment.
            SelectedInstall {
                current: Current::Active(receipt),
            }
        }

        #[test]
        fn exact_record_reconciles_with_an_independently_supplied_head() {
            let trusted = selected(receipt());
            let recorded = receipt();
            let binding = reconcile(&trusted, Some(&recorded)).ok().unwrap();
            assert_eq!(*binding.launch_receipt(), recorded);
        }

        #[test]
        fn missing_record_is_a_managed_error_not_a_fallback() {
            assert_eq!(
                reconcile(&selected(receipt()), None).err(),
                Some(Rejected::Missing)
            );
        }

        #[test]
        fn every_identity_coordinate_and_launch_are_matched_exactly() {
            let good = receipt();
            let trusted = selected(good);
            let wrong = [
                Receipt {
                    scope: [9; 16],
                    ..good
                },
                Receipt {
                    installation: [9; 16],
                    ..good
                },
                Receipt {
                    export: [9; 16],
                    ..good
                },
                Receipt {
                    generation: generation(1),
                    ..good
                },
                Receipt {
                    generation: generation(3),
                    ..good
                },
                Receipt {
                    launch_digest: [9; 32],
                    ..good
                },
            ];
            for recorded in wrong {
                assert_eq!(
                    reconcile(&trusted, Some(&recorded)).err(),
                    Some(Rejected::Mismatch)
                );
            }
        }

        #[test]
        fn reinstall_with_identical_bytes_does_not_inherit_owner() {
            let record = receipt();
            let trusted = selected(Receipt {
                installation: [9; 16],
                ..record
            });
            assert_eq!(
                reconcile(&trusted, Some(&record)).err(),
                Some(Rejected::Mismatch)
            );
        }

        #[test]
        fn retired_owner_refuses_even_the_old_exact_receipt() {
            let trusted = SelectedInstall {
                current: Current::Retired,
            };
            assert_eq!(
                reconcile(&trusted, Some(&receipt())).err(),
                Some(Rejected::Retired)
            );
            assert_eq!(reconcile(&trusted, None).err(), Some(Rejected::Retired));
        }
    }
}
