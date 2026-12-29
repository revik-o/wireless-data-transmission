class PairingScreen:
    def __init__(self, rules):
        self.rules = rules
        self.shown = False
        self.closes_at = 0
        self.token = None
        self.shown_tokens = set()
        self.used_tokens = set()

    def open(self, clock_milliseconds, token):
        self.shown = True
        self.closes_at = clock_milliseconds + self.rules.screen_milliseconds
        self.token = token
        self.shown_tokens.add(token)

    def close(self):
        self.shown = False

    def is_open(self, clock_milliseconds):
        return self.shown and clock_milliseconds < self.closes_at

    def token_is_valid(self, token, clock_milliseconds):
        known = token is not None and (token == self.token or (token in self.shown_tokens and not self.rules.reopening_ends_old_tokens))
        still_shown = self.shown or not self.rules.token_ends_with_the_screen
        return known and still_shown and token not in self.used_tokens and clock_milliseconds < self.closes_at

    def use(self, token):
        self.used_tokens.add(token)
