from listener_reference import listener_is_open
from scenario_builder import Scenario
from scenario_pairing_cases import TRUSTED_DEVICE, paired_trust_store, setup
from scenario_trust_cases import alive

FIRST_STRANGER = "first stranger"
SECOND_STRANGER = "second stranger"


class ListenerScript:
    def __init__(self, identifier, name, visibility, pairing_screen_open, *labels, trusted=()):
        self.visibility = visibility
        self.pairing_screen_open = pairing_screen_open
        self.presence_sessions = []
        self.scenario = Scenario(identifier, name, setup(*labels, qr_code=False, visibility=visibility, pairingScreenOpen=pairing_screen_open, trustStore=paired_trust_store(trusted)), test_clock=True)
        self.expect_listener()

    def expect_listener(self):
        self.scenario.expect(localState={"listener": {"open": listener_is_open(self.visibility, self.pairing_screen_open)}})
        return self

    def set_visibility(self, visibility):
        self.visibility = visibility
        self.scenario.local("setVisibility", visibility=visibility)
        for label, session in self.presence_sessions:
            self.scenario.expect_message(label, self.presence_status(), session=session)
        return self.expect_listener()

    def presence_status(self):
        return {"type": "presenceStatus", "visibility": self.visibility}

    def set_pairing_screen(self, open_screen):
        self.pairing_screen_open = open_screen
        self.scenario.local("openPairingScreen" if open_screen else "closePairingScreen")
        return self.expect_listener()

    def connect(self, label, purpose, session=None):
        self.scenario.connect(label, purpose, session)
        if not listener_is_open(self.visibility, self.pairing_screen_open):
            self.scenario.expect(label, session=session, connectionRefused=True)
            return self
        if purpose == "presence":
            self.presence_sessions.append((label, session))
            self.scenario.expect_message(label, self.presence_status(), session=session)
        alive(self.scenario, label, session)
        return self

    def expect_alive(self, label, session=None):
        alive(self.scenario, label, session)
        return self


def listener_scenarios():
    hidden = ListenerScript("trust-hidden-device-without-the-pairing-screen-has-no-listening-socket", "A hidden device with the pairing screen closed has no listening socket: a trusted device's connection is refused; opening the pairing screen opens the listener for a stranger's control session; closing the screen closes the listener but not that session; with visibility trustedOnly the listener is open again, and turning hidden closes it while the open presence session stays", "hidden", False, TRUSTED_DEVICE, FIRST_STRANGER, SECOND_STRANGER, trusted=[TRUSTED_DEVICE])
    hidden.connect(TRUSTED_DEVICE, "presence", "refused")
    hidden.set_pairing_screen(True).connect(FIRST_STRANGER, "control")
    hidden.set_pairing_screen(False).expect_alive(FIRST_STRANGER).connect(SECOND_STRANGER, "control")
    hidden.set_visibility("trustedOnly").connect(TRUSTED_DEVICE, "presence", "presence")
    hidden.set_visibility("hidden").expect_alive(TRUSTED_DEVICE, "presence").connect(SECOND_STRANGER, "control", "again")
    return [hidden.scenario]
