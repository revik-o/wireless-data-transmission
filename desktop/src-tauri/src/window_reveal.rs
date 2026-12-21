use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

use tauri::webview::PageLoadEvent;
use tauri::{Runtime, Window};

use crate::{StartupMarks, WindowRevealTrigger};

pub trait RevealableWindow {
    fn reveal(&self) -> tauri::Result<()>;
}

impl<RuntimeKind: Runtime> RevealableWindow for Window<RuntimeKind> {
    fn reveal(&self) -> tauri::Result<()> {
        self.show()
    }
}

pub struct WindowReveal {
    revealed: AtomicBool,
    startup_marks: Arc<StartupMarks>,
}

impl WindowReveal {
    pub const FALLBACK_DELAY: Duration = Duration::from_millis(1_000);

    pub fn new(startup_marks: Arc<StartupMarks>) -> Self {
        Self {
            revealed: AtomicBool::new(false),
            startup_marks,
        }
    }

    pub fn reveal_once(&self, window: &impl RevealableWindow, trigger: WindowRevealTrigger) -> bool {
        if self.revealed.swap(true, Ordering::AcqRel) {
            return false;
        }
        match window.reveal() {
            Ok(()) => {
                self.startup_marks.record_window_shown(trigger);
                true
            }
            Err(tauri::Error::WindowNotFound) => {
                tracing::warn!("the main window no longer exists, so it is not shown");
                false
            }
            Err(failure) => {
                tracing::warn!(%failure, "the main window could not be shown, a later trigger will try again");
                self.revealed.store(false, Ordering::Release);
                false
            }
        }
    }

    pub fn reveal_on_page_load(&self, event: PageLoadEvent, window: &impl RevealableWindow) -> bool {
        event == PageLoadEvent::Started && self.reveal_once(window, WindowRevealTrigger::PageLoadStarted)
    }

    pub async fn reveal_after(&self, delay: Duration, window: &impl RevealableWindow) {
        tokio::time::sleep(delay).await;
        self.reveal_once(window, WindowRevealTrigger::FallbackTimer);
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::atomic::{AtomicUsize, Ordering};
    use std::time::Duration;

    use tauri::webview::PageLoadEvent;

    use super::{RevealableWindow, WindowReveal};
    use crate::{ManualMonotonicClock, StartupMark, StartupMarks, WindowRevealTrigger};

    #[derive(Default)]
    struct CountingWindow {
        reveals: AtomicUsize,
        failures_before_success: AtomicUsize,
        window_is_gone: bool,
    }

    impl CountingWindow {
        fn failing_first(times: usize) -> Self {
            Self {
                failures_before_success: AtomicUsize::new(times),
                ..Self::default()
            }
        }

        fn reveal_count(&self) -> usize {
            self.reveals.load(Ordering::SeqCst)
        }
    }

    impl RevealableWindow for CountingWindow {
        fn reveal(&self) -> tauri::Result<()> {
            self.reveals.fetch_add(1, Ordering::SeqCst);
            if self.window_is_gone {
                return Err(tauri::Error::WindowNotFound);
            }
            let remaining = self.failures_before_success.load(Ordering::SeqCst);
            if remaining > 0 {
                self.failures_before_success.store(remaining - 1, Ordering::SeqCst);
                return Err(tauri::Error::FailedToReceiveMessage);
            }
            Ok(())
        }
    }

    fn reveal_with_marks() -> (WindowReveal, Arc<StartupMarks>) {
        let marks = Arc::new(StartupMarks::in_memory(Arc::new(ManualMonotonicClock::starting_at(1))));
        (WindowReveal::new(marks.clone()), marks)
    }

    #[test]
    fn the_window_stays_hidden_until_the_page_load_started() {
        let (reveal, marks) = reveal_with_marks();
        let window = CountingWindow::default();

        assert!(!reveal.reveal_on_page_load(PageLoadEvent::Finished, &window));
        assert_eq!(window.reveal_count(), 0);
        assert_eq!(marks.entries().len(), 0);

        assert!(reveal.reveal_on_page_load(PageLoadEvent::Started, &window));
        assert_eq!(window.reveal_count(), 1);
    }

    #[test]
    fn the_first_reveal_shows_the_window_and_later_ones_do_nothing() {
        let (reveal, _marks) = reveal_with_marks();
        let window = CountingWindow::default();

        assert!(reveal.reveal_once(&window, WindowRevealTrigger::PageLoadStarted));
        assert!(!reveal.reveal_once(&window, WindowRevealTrigger::FallbackTimer));

        assert_eq!(window.reveal_count(), 1);
    }

    #[test]
    fn the_winning_trigger_is_recorded_once_with_the_window_shown_mark() {
        let (reveal, marks) = reveal_with_marks();
        let window = CountingWindow::default();

        reveal.reveal_once(&window, WindowRevealTrigger::PageLoadStarted);
        reveal.reveal_once(&window, WindowRevealTrigger::FallbackTimer);

        let entries = marks.entries();
        assert_eq!(entries.len(), 1);
        assert_eq!(entries[0].mark(), StartupMark::WindowShown);
        let line = serde_json::to_value(&entries[0]).unwrap();
        assert_eq!(line["revealedBy"], "pageLoadStarted");
    }

    #[test]
    fn a_failed_show_is_retried_by_the_next_trigger_and_leaves_no_mark() {
        let (reveal, marks) = reveal_with_marks();
        let window = CountingWindow::failing_first(1);

        assert!(!reveal.reveal_once(&window, WindowRevealTrigger::PageLoadStarted));
        assert_eq!(marks.entries().len(), 0);

        assert!(reveal.reveal_once(&window, WindowRevealTrigger::FallbackTimer));
        assert!(!reveal.reveal_once(&window, WindowRevealTrigger::FallbackTimer));

        assert_eq!(window.reveal_count(), 2);
        let line = serde_json::to_value(&marks.entries()[0]).unwrap();
        assert_eq!(line["revealedBy"], "fallbackTimer");
    }

    #[test]
    fn a_window_that_no_longer_exists_is_not_retried() {
        let (reveal, marks) = reveal_with_marks();
        let window = CountingWindow {
            window_is_gone: true,
            ..CountingWindow::default()
        };

        assert!(!reveal.reveal_once(&window, WindowRevealTrigger::PageLoadStarted));
        assert!(!reveal.reveal_once(&window, WindowRevealTrigger::FallbackTimer));

        assert_eq!(window.reveal_count(), 1);
        assert_eq!(marks.entries().len(), 0);
    }

    #[tokio::test(start_paused = true)]
    async fn the_timer_shows_a_window_whose_page_never_started() {
        let (reveal, marks) = reveal_with_marks();
        let window = CountingWindow::default();

        let waiting = reveal.reveal_after(WindowReveal::FALLBACK_DELAY, &window);
        tokio::pin!(waiting);
        tokio::time::advance(Duration::from_millis(999)).await;
        assert!(futures::poll!(&mut waiting).is_pending());
        assert_eq!(window.reveal_count(), 0);

        tokio::time::advance(Duration::from_millis(1)).await;
        waiting.await;

        assert_eq!(window.reveal_count(), 1);
        let line = serde_json::to_value(&marks.entries()[0]).unwrap();
        assert_eq!(line["revealedBy"], "fallbackTimer");
    }

    #[tokio::test(start_paused = true)]
    async fn the_timer_does_nothing_when_the_page_started_first() {
        let (reveal, _marks) = reveal_with_marks();
        let window = CountingWindow::default();

        assert!(reveal.reveal_once(&window, WindowRevealTrigger::PageLoadStarted));
        reveal.reveal_after(WindowReveal::FALLBACK_DELAY, &window).await;

        assert_eq!(window.reveal_count(), 1);
    }

    #[test]
    fn the_fallback_delay_is_one_second() {
        assert_eq!(WindowReveal::FALLBACK_DELAY, Duration::from_secs(1));
    }
}
