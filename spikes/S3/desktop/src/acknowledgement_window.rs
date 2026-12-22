#[derive(Clone, Copy, Debug)]
pub struct AcknowledgementWindow {
    maximum_unacknowledged_batches: u64,
    sent_batches: u64,
    acknowledged_batches: u64,
}

impl AcknowledgementWindow {
    pub fn new(maximum_unacknowledged_batches: u64) -> Self {
        Self {
            maximum_unacknowledged_batches,
            sent_batches: 0,
            acknowledged_batches: 0,
        }
    }

    pub fn starting_at_batch(maximum_unacknowledged_batches: u64, batch_number: u64) -> Self {
        Self {
            maximum_unacknowledged_batches,
            sent_batches: batch_number,
            acknowledged_batches: batch_number,
        }
    }

    pub fn is_full(&self) -> bool {
        self.unacknowledged_batches() >= self.maximum_unacknowledged_batches
    }

    pub fn has_unacknowledged_batches(&self) -> bool {
        self.unacknowledged_batches() > 0
    }

    pub fn next_acknowledged_batch(&self) -> u64 {
        self.acknowledged_batches
    }

    pub fn record_batch_sent(&mut self) {
        self.sent_batches += 1;
    }

    pub fn record_batch_acknowledged(&mut self) {
        self.acknowledged_batches += 1;
    }

    fn unacknowledged_batches(&self) -> u64 {
        self.sent_batches - self.acknowledged_batches
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_new_window_is_empty_and_not_full() {
        let window = AcknowledgementWindow::new(2);

        assert!(!window.is_full());
        assert!(!window.has_unacknowledged_batches());
        assert_eq!(window.next_acknowledged_batch(), 0);
    }

    #[test]
    fn a_window_starting_at_a_batch_is_empty_and_expects_that_batch() {
        let window = AcknowledgementWindow::starting_at_batch(2, 5);

        assert!(!window.has_unacknowledged_batches());
        assert_eq!(window.next_acknowledged_batch(), 5);
    }

    #[test]
    fn the_window_is_full_at_the_maximum_and_frees_with_one_acknowledgement() {
        let mut window = AcknowledgementWindow::new(2);

        window.record_batch_sent();
        assert!(!window.is_full());
        window.record_batch_sent();
        assert!(window.is_full());
        window.record_batch_acknowledged();
        assert!(!window.is_full());
        assert_eq!(window.next_acknowledged_batch(), 1);
    }

    #[test]
    fn a_sender_that_waits_before_each_new_batch_never_has_more_than_the_maximum_in_flight() {
        let mut window = AcknowledgementWindow::new(2);
        let mut highest_in_flight = 0;
        let mut in_flight = 0u64;

        for _ in 0..20 {
            while window.is_full() {
                window.record_batch_acknowledged();
                in_flight -= 1;
            }
            window.record_batch_sent();
            in_flight += 1;
            highest_in_flight = highest_in_flight.max(in_flight);
        }

        assert_eq!(highest_in_flight, 2);
        assert!(window.has_unacknowledged_batches());
    }
}
