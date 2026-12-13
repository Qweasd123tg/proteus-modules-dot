pub(crate) struct TaskCoordinator;
impl TaskCoordinator {
    pub(super) async fn permits_parallelism(&self, _: usize) -> bool {
        unreachable!()
    }
}
