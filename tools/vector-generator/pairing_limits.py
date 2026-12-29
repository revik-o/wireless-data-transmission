class RequestRate:
    def __init__(self, rules):
        self.rules = rules
        self.counted = []

    def is_used_up(self, fingerprint, is_trusted, clock_milliseconds):
        recent = [(peer, in_total) for time, peer, in_total in self.counted if clock_milliseconds - time < self.rules.rate_window_milliseconds]
        if sum(1 for peer, _ in recent if peer == fingerprint) >= self.rules.requests_per_fingerprint:
            return True
        return not is_trusted and sum(1 for _, in_total in recent if in_total) >= self.rules.requests_of_unknown_devices

    def count(self, fingerprint, is_trusted, clock_milliseconds):
        in_total = not is_trusted or not self.rules.trusted_outside_total
        self.counted.append((clock_milliseconds, fingerprint, in_total))


class PauseOfUnknownDevices:
    def __init__(self, rules):
        self.rules = rules
        self.attempts_without_trust = 0

    def is_paused(self):
        return self.attempts_without_trust >= self.rules.attempts_before_pause

    def reset(self):
        self.attempts_without_trust = 0

    def note_an_end_without_trust(self, counts):
        if counts:
            self.attempts_without_trust += 1
        elif self.rules.uncounted_end_ends_the_pause and self.is_paused():
            self.reset()
        elif self.rules.uncounted_attempt_breaks_the_row and not self.is_paused():
            self.reset()
