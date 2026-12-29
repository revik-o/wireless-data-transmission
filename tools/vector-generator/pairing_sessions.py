from pairing_rules import OWN_SESSION, UNKNOWN_SESSIONS_IN_TOTAL, UNKNOWN_SESSIONS_PER_FINGERPRINT


class Sessions:
    def __init__(self):
        self.open_links = {}
        self.token_sessions = {}

    def is_over_the_limit_of_unknown_devices(self, fingerprint, trust):
        unknown = [peer for link, peer in self.open_links.items() if link[1] != OWN_SESSION and link not in self.token_sessions and peer not in trust]
        return unknown.count(fingerprint) >= UNKNOWN_SESSIONS_PER_FINGERPRINT or len(unknown) >= UNKNOWN_SESSIONS_IN_TOTAL

    def forget(self, link):
        del self.open_links[link]
        self.token_sessions.pop(link, None)
