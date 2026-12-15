use crate::{StartupStall, StartupStallChoice};

pub trait StartupStallPresenter: Send + Sync {
    fn present(&self, stall: &StartupStall) -> impl Future<Output = StartupStallChoice> + Send;
}
