class LedgerViolation(Exception):
    pass


class LedgerPart:
    def required(self, step_input, state):
        return {}

    def check_input(self, step_input):
        return None

    def observe_input(self, step_input, state_before, sessions):
        return None

    def observe_ignored(self, step_input, state_before, sessions):
        self.observe_input(step_input, state_before, sessions)

    def observe_timer(self, step_input, required):
        return None

    def observe_outputs(self, step_input, outputs, required):
        return None

    def end_step(self, step_input, outputs, state_after, running):
        return None

    def finish(self):
        return None
