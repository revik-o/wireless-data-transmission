class ResultSteps:
    def trust_when_both_confirmed(self, attempt):
        if attempt.confirmed_here and attempt.confirmed_there:
            self.store_trust(attempt)
            self.send_result(attempt, True)

    def store_trust(self, attempt):
        attempt.earlier_trust = self.trust.get(attempt.peer)
        attempt.stored_trust = True
        self.trust[attempt.peer] = "pairing"

    def restore_trust(self, attempt):
        if not attempt.stored_trust:
            return
        attempt.stored_trust = False
        self.trust.pop(attempt.peer)
        if attempt.earlier_trust is not None:
            self.trust[attempt.peer] = attempt.earlier_trust

    def send_result(self, attempt, trusted, reason=None):
        attempt.result_sent = trusted
        self.emit("message", attempt.link, {"type": "pairingResult", "trusted": trusted, **({"failureReason": reason} if reason else {})})
        if not trusted:
            self.restore_trust(attempt)
            attempt.deadlines = {name: time for name, time in attempt.deadlines.items() if name == "pairing"}
            self.finish(attempt)
            if attempt.link in self.sessions.token_sessions:
                self.close_by_device(attempt.link)
        if attempt.result_received:
            self.complete(attempt)

    def result_received(self, link, trusted, reason=None):
        if not self.is_usable(link, needs_an_attempt=True):
            return
        attempt = self.attempts[link]
        attempt.result_received = True
        if attempt.result_sent is None and trusted and attempt.by_qr_code and attempt.initiated_here:
            self.store_trust(attempt)
            self.send_result(attempt, True)
        elif attempt.result_sent is None:
            if trusted:
                self.emit("error", link, "unexpectedMessage")
            self.send_result(attempt, False, "cancelled" if trusted else reason)
        else:
            if not trusted:
                self.restore_trust(attempt)
            self.complete(attempt)

    def complete(self, attempt):
        attempt.deadlines.clear()
        self.finish(attempt)
        if attempt.link in self.open_links and (attempt.initiated_here or attempt.link in self.sessions.token_sessions):
            self.close_by_device(attempt.link)

    def finish(self, attempt):
        if attempt.over:
            return
        attempt.over = True
        if attempt.stored_trust:
            self.pause.reset()
            return
        self.pause.note_an_end_without_trust(self.counts_toward_the_pause(attempt))

    def counts_toward_the_pause(self, attempt):
        had_a_code = attempt.code or self.rules.pause_counts_attempts_without_code
        own = attempt.initiated_here or (attempt.started_by_user and not self.rules.own_start_counts)
        unanswered = attempt.result_sent is False and not attempt.result_received
        if unanswered and not self.rules.unanswered_false_result_counts:
            return False
        return had_a_code and attempt.from_unknown_device and not (own or attempt.by_qr_code or self.screen_is_open())
