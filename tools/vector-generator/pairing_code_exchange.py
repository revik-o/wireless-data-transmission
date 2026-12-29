class CodeExchangeSteps:
    def commit_to_exchange(self, link, **attributes):
        attempt = self.begin(link, **attributes)
        attempt.commitment = "sent"
        attempt.deadlines["nonce"] = self.clock_milliseconds + self.rules.nonce_milliseconds
        attempt.deadlines["pairing"] = self.clock_milliseconds + self.rules.pairing_milliseconds
        self.emit("sas", link, "sasCommitment")
        return attempt

    def commitment_received(self, link, nonce):
        if not self.is_usable(link):
            return
        attempt = self.attempts.get(link)
        if attempt is None or not attempt.initiated_here or attempt.by_qr_code or attempt.commitment is not None or attempt.result_sent is not None:
            self.emit("error", link, "unexpectedMessage")
            return
        attempt.commitment = nonce
        attempt.deadlines.pop("commitment", None)
        attempt.deadlines["reveal"] = self.clock_milliseconds + self.rules.reveal_milliseconds
        self.emit("sas", link, "sasNonce")

    def nonce_received(self, link):
        if not self.is_usable(link):
            return
        attempt = self.attempts.get(link)
        if attempt is None or attempt.initiated_here or attempt.by_qr_code or attempt.commitment is None or attempt.nonce_seen or attempt.result_sent is not None:
            self.emit("error", link, "unexpectedMessage")
            return
        attempt.nonce_seen = True
        attempt.deadlines.pop("nonce", None)
        if self.holder() not in (None, attempt):
            self.send_result(attempt, False, "busy")
            return
        self.emit("sas", link, "sasReveal")
        self.show_code(attempt)

    def reveal_received(self, link, nonce):
        if not self.is_usable(link):
            return
        attempt = self.attempts.get(link)
        if attempt is None or not attempt.initiated_here or attempt.commitment is None or attempt.code or attempt.result_sent is not None:
            self.emit("error", link, "unexpectedMessage")
            return
        attempt.deadlines.pop("reveal", None)
        if nonce != attempt.commitment:
            self.send_result(attempt, False, "sasMismatch")
            return
        self.show_code(attempt)

    def show_code(self, attempt):
        attempt.code = True
        self.emit("code", attempt.link)

    def confirmation_received(self, link, confirmed):
        if not self.is_usable(link):
            return
        attempt = self.attempts.get(link)
        if attempt is None or attempt.by_qr_code or not attempt.code or attempt.result_sent is not None:
            self.emit("error", link, "unexpectedMessage")
        elif not confirmed:
            self.send_result(attempt, False, "sasMismatch")
        else:
            attempt.confirmed_there = True
            self.trust_when_both_confirmed(attempt)

    def answer(self, link, codes_match):
        if not self.is_usable(link, needs_an_attempt=True):
            return
        attempt = self.attempts[link]
        attempt.confirmed_here = codes_match
        self.emit("message", link, {"type": "pairingConfirmation", "sasConfirmed": codes_match})
        if codes_match:
            self.trust_when_both_confirmed(attempt)
        else:
            self.send_result(attempt, False, "sasMismatch")
