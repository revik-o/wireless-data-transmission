from pairing_attempt import Attempt
from pairing_code_exchange import CodeExchangeSteps
from pairing_limits import PauseOfUnknownDevices, RequestRate
from pairing_results import ResultSteps
from pairing_rules import CROSSING, EXCHANGE, INVALID_TOKEN, LIMITED, OWN_SESSION, PLACE_HELD, REPEATED, VALID_TOKEN
from pairing_screen import PairingScreen
from pairing_sessions import Sessions


class PairingDevice(CodeExchangeSteps, ResultSteps):
    def __init__(self, rules, trust, screen_open, token, fingerprint, visibility="everyone"):
        self.rules = rules
        self.trust = dict(trust)
        self.visibility = visibility
        self.fingerprint = fingerprint
        self.clock_milliseconds = 0
        self.screen = PairingScreen(rules)
        self.rate = RequestRate(rules)
        self.pause = PauseOfUnknownDevices(rules)
        self.sessions = Sessions()
        self.open_links = self.sessions.open_links
        self.attempts = {}
        self.user_attempt = None
        self.timed_out = False
        self.outputs = []
        self.misuses = []
        if screen_open:
            self.open_pairing_screen(True, token)

    def take_outputs(self):
        outputs, self.outputs = self.outputs, []
        return outputs

    def emit(self, kind, link, value=None):
        self.outputs.append((kind, link, value))

    def is_usable(self, link, needs_an_attempt=False):
        if link in self.open_links and (link in self.attempts or not needs_an_attempt):
            return True
        self.misuses.append(f"{link} is not open, or has no attempt, at this step")
        return False

    def connect(self, link, fingerprint, intent_token=None):
        self.attempts.pop(link, None)
        self.sessions.token_sessions.pop(link, None)
        if fingerprint not in self.trust and self.visibility != "everyone" and not self.screen_is_open():
            self.refuse(link, "untrustedPeer")
            return
        if fingerprint not in self.trust and intent_token is not None and self.token_is_valid(intent_token):
            self.sessions.token_sessions[link] = intent_token
        elif fingerprint not in self.trust and self.sessions.is_over_the_limit_of_unknown_devices(fingerprint, self.trust):
            if intent_token is not None:
                self.refuse(link, "limitExceeded")
                return
            self.misuses.append(f"{link} is over the limit of sessions of unknown devices")
        self.open_links[link] = fingerprint

    def refuse(self, link, code):
        self.emit("error", link, code)
        self.emit("closed", link)

    def refuse_and_close(self, link, code):
        self.emit("error", link, code)
        self.close_by_device(link)

    def screen_is_open(self):
        return self.screen.is_open(self.clock_milliseconds)

    def token_is_valid(self, token):
        return self.screen.token_is_valid(token, self.clock_milliseconds)

    def begin(self, link, **attributes):
        peer = self.open_links[link]
        self.attempts[link] = Attempt(link, peer, peer not in self.trust, **attributes)
        return self.attempts[link]

    def holder(self):
        return next((attempt for attempt in self.attempts.values() if attempt.holds_the_place()), None)

    def fits_the_session(self, link, token):
        return not self.rules.token_is_bound_to_its_session or self.sessions.token_sessions.get(link, token) == token

    def rate_is_used_up(self, fingerprint):
        return self.rate.is_used_up(fingerprint, fingerprint in self.trust, self.clock_milliseconds)

    def count_toward_the_rate(self, fingerprint):
        self.rate.count(fingerprint, fingerprint in self.trust, self.clock_milliseconds)

    def is_paused_for(self, fingerprint):
        return fingerprint not in self.trust and self.pause.is_paused()

    def crosses(self, fingerprint, token):
        own = self.user_attempt
        return token is None and own is not None and own.initiated_here and not (own.over or own.by_qr_code or own.crossed) and own.peer == fingerprint and own.commitment is None

    def offer(self, link):
        if not self.is_usable(link):
            return
        fingerprint = self.open_links[link]
        if self.rate_is_used_up(fingerprint):
            self.refuse_and_close(link, "rateLimited")
            return
        self.count_toward_the_rate(fingerprint)
        self.emit("sas", link, "sasCommitment")

    def request(self, link, token=None):
        if not self.is_usable(link):
            return
        fingerprint = self.open_links[link]
        if token is None and link in self.sessions.token_sessions and link not in self.attempts:
            self.refuse_and_close(link, "untrustedPeer")
            return
        fitting = {
            REPEATED: link in self.attempts,
            VALID_TOKEN: self.token_is_valid(token) and self.fits_the_session(link, token),
            CROSSING: self.crosses(fingerprint, token),
            LIMITED: self.rate_is_used_up(fingerprint) or self.is_paused_for(fingerprint),
            INVALID_TOKEN: token is not None,
            PLACE_HELD: self.holder() is not None,
            EXCHANGE: True,
        }
        check = next(name for name in self.rules.request_checks if fitting[name])
        if check in self.rules.counted_checks:
            self.count_toward_the_rate(fingerprint)
        if check == VALID_TOKEN:
            self.pair_by_qr_code(link, token)
        elif check == CROSSING:
            self.join(link)
        elif check == LIMITED:
            self.refuse_and_close(link, "rateLimited")
        elif check == INVALID_TOKEN:
            self.send_result(self.begin(link, by_qr_code=True), False, "pairingRejected")
        elif check == PLACE_HELD:
            self.send_result(self.begin(link), False, "busy")
        elif check == EXCHANGE:
            self.commit_to_exchange(link)

    def pair_by_qr_code(self, link, token):
        holder = self.holder()
        attempt = self.begin(link, by_qr_code=True)
        if holder is not None and not holder.may_be_taken_over():
            self.send_result(attempt, False, "busy")
            return
        if holder is not None:
            self.send_result(holder, False, "busy")
        self.screen.use(token)
        attempt.deadlines["pairing"] = self.clock_milliseconds + self.rules.pairing_milliseconds
        self.store_trust(attempt)
        self.send_result(attempt, True)

    def join(self, link):
        own = self.user_attempt
        peer = self.open_links[link]
        smaller_here = self.fingerprint is not None and self.fingerprint < peer
        if own.request_sent and smaller_here == self.rules.smaller_fingerprint_survives:
            own.crossed = True
            self.refuse_and_close(link, "duplicateSession")
            return
        own.over = True
        own.deadlines.clear()
        if own.link in self.open_links:
            self.close_by_device(own.link)
        elif not own.request_sent:
            self.emit("noConnection", own.link)
        self.user_attempt = self.commit_to_exchange(link, started_by_user=True, crossed=True)

    def close_by_device(self, link):
        self.sessions.forget(link)
        self.emit("closed", link)

    def close_by_peer(self, link):
        if not self.is_usable(link):
            return
        del self.open_links[link]
        if link in self.attempts:
            self.attempts[link].deadlines.clear()
            self.finish(self.attempts[link])

    def open_pairing_screen(self, is_open, token=None):
        if not is_open:
            self.screen.close()
            return
        self.screen.open(self.clock_milliseconds, token)
        self.pause.reset()

    def start(self, label, fingerprint, by_qr_code=False):
        if not self.rules.start_resets_after_the_takeover:
            self.pause.reset()
        self.take_the_place_for_the_user(label, fingerprint, by_qr_code)
        if self.rules.start_resets_after_the_takeover:
            self.pause.reset()

    def take_the_place_for_the_user(self, label, fingerprint, by_qr_code):
        link = (label, OWN_SESSION)
        running = next((attempt for attempt in self.attempts.values() if attempt.peer == fingerprint and not attempt.over), None)
        if running is not None:
            running.started_by_user = True
            self.user_attempt = running
            self.emit("noConnection", link)
            return
        holder = self.holder()
        if holder is not None and holder.result_sent:
            holder.deadlines.clear()
            self.finish(holder)
            self.close_by_device(holder.link)
        elif holder is not None:
            if not holder.may_be_taken_over():
                self.misuses.append(f"{holder.link} holds the place, and the user has to cancel it before another start")
            self.send_result(holder, False, "busy")
        self.user_attempt = Attempt(link, fingerprint, fingerprint not in self.trust, initiated_here=True, started_by_user=True, by_qr_code=by_qr_code)
        self.attempts[link] = self.user_attempt

    def listen(self, label, token=None):
        attempt = self.attempts.get((label, OWN_SESSION))
        if attempt is None or attempt.over:
            self.misuses.append(f"{label} has no own attempt that could send its request")
            return
        self.open_links[attempt.link] = attempt.peer
        attempt.request_sent = True
        if not attempt.by_qr_code:
            attempt.deadlines["commitment"] = self.clock_milliseconds + self.rules.commitment_milliseconds
        attempt.deadlines["pairing"] = self.clock_milliseconds + self.rules.pairing_milliseconds
        self.emit("message", attempt.link, {"type": "pairingRequest", **({"pairingToken": token} if token else {})})

    def start_fails(self, label):
        attempt = self.attempts.get((label, OWN_SESSION))
        if attempt is None or attempt.over or attempt.request_sent:
            self.misuses.append(f"{label} has no own attempt that could fail before its session")
            return
        self.finish(attempt)

    def duplicate_session_received(self, label):
        attempt = self.attempts.get((label, OWN_SESSION))
        if attempt is not None and not attempt.over:
            del self.open_links[attempt.link]
            attempt.deadlines = {"crossing": self.clock_milliseconds + self.rules.crossing_milliseconds}

    def cancel(self, link):
        if self.is_usable(link, needs_an_attempt=True):
            self.send_result(self.attempts[link], False, "cancelled")

    def advance(self, milliseconds):
        target = self.clock_milliseconds + milliseconds
        while True:
            due = [(time, name, attempt) for attempt in self.attempts.values() for name, time in attempt.deadlines.items() if time <= target]
            if not due:
                break
            time, name, attempt = min(due, key=lambda entry: entry[0])
            self.clock_milliseconds = time
            del attempt.deadlines[name]
            if name == "crossing":
                self.timed_out = True
                self.finish(attempt)
            elif name == "pairing" and attempt.result_sent is not None:
                self.close_by_device(attempt.link)
                self.finish(attempt)
            else:
                self.send_result(attempt, False, "pairingTimedOut")
        self.clock_milliseconds = target
