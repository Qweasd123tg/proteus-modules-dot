use super::{Locations, Source, schema::{Catalog, Entry}};
use crate::packages::Contents;
pub(super) fn prepare(_: &Locations, _: &Source, _: &Catalog, _: &Entry) -> anyhow::Result<Contents> {
    unreachable!("catalog template oracle uses the packaged folder fixture, not a catalog workspace build")
}
