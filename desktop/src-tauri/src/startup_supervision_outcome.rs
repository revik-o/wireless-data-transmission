#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StartupSupervisionOutcome {
    Settled,
    QuitRequested,
}

impl StartupSupervisionOutcome {
    pub const QUIT_EXIT_CODE: i32 = 1;
}
