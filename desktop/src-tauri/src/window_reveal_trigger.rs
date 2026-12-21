#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum WindowRevealTrigger {
    PageLoadStarted,
    FallbackTimer,
}

impl WindowRevealTrigger {
    pub const fn as_text(self) -> &'static str {
        match self {
            Self::PageLoadStarted => "pageLoadStarted",
            Self::FallbackTimer => "fallbackTimer",
        }
    }
}
