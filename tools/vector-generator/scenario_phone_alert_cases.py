from message_bases import variant
from scenario_builder import Scenario, peer_identity

COMPUTER = "computer"
SECOND_PHONE = "second phone"
PHONE = "phone"
QUEUE_LIMIT = 50
KEEP_MILLISECONDS = 600000
SUBSCRIBED = variant("phoneAlertSubscription", {"enabled": True})
UNSUBSCRIBED = variant("phoneAlertSubscription", {"enabled": False})
SWITCHES_ON = {"calls": True, "answer": True, "messages": True, "textReplies": True}


def alert_identifier(number):
    return f"{number:08x}-1111-4222-8333-000000000000"


def message_alert(number, text="hello"):
    return variant("phoneMessage", {"messageIdentifier": alert_identifier(number), "messageText": text})


def missed_call(number):
    return variant("callStateChanged", {"callIdentifier": alert_identifier(number), "callState": "missed"})


def ringing_call(number):
    return variant("callStateChanged", {"callIdentifier": alert_identifier(number), "callState": "ringing"})


def alert_state(switches):
    commands = (["answer", "decline"] if switches["answer"] else []) + (["replyWithMessage"] if switches["textReplies"] else [])
    return variant("phoneAlertState", {"callEventsShared": switches["calls"], "messageEventsShared": switches["messages"], "callCommandsAllowed": commands})


class PhoneScenario(Scenario):
    def __init__(self, identifier, name, setup, test_clock=False):
        super().__init__(identifier, name, setup, test_clock)
        self.switches = setup["phoneSwitches"][COMPUTER]

    def change_switches(self, **changes):
        self.switches = {**self.switches, **changes}
        return self.local("setPhoneSwitches", peer=COMPUTER, switches=self.switches).expect_message(COMPUTER, alert_state(self.switches))


def phone_setup(*, switches=None, **changes):
    return {"deviceRole": "phone", "visibility": "everyone", "trustStore": [{"peer": COMPUTER, "source": "pairing"}], "peers": [peer_identity(COMPUTER)], "phoneSwitches": {COMPUTER: switches or SWITCHES_ON}, **changes}


def phone_scenario(identifier, name, test_clock=False, **changes):
    scenario = PhoneScenario(identifier, name, phone_setup(**changes), test_clock=test_clock)
    scenario.connect(COMPUTER, "presence", capabilities=["transfer", "presence"])
    scenario.expect_message(COMPUTER, alert_state(scenario.switches))
    return scenario


def subscribe(scenario, message=SUBSCRIBED, session=None):
    return scenario.send(COMPUTER, message, session)


def reopened(scenario, session=None):
    scenario.peer(COMPUTER, "close", session).connect(COMPUTER, "presence", session, capabilities=["transfer", "presence"]).expect_message(COMPUTER, alert_state(scenario.switches), session=session)
    return scenario


def sending_cases():
    before = phone_scenario("phone-alerts-nothing-before-the-first-subscription", "The phone sends no alert before the first subscription arrives, and sends live alerts after it")
    before.local("phoneAlert", alert=ringing_call(1)).expect(COMPUTER, noMessage=True)
    subscribe(before).local("phoneAlert", alert=ringing_call(2)).expect_message(COMPUTER, ringing_call(2))
    disabled = phone_scenario("phone-alerts-nothing-while-the-subscription-is-disabled", "A subscription with enabled false stops all alerts")
    subscribe(disabled, UNSUBSCRIBED).local("phoneAlert", alert=message_alert(1)).expect(COMPUTER, noMessage=True)
    subscribe(disabled).local("phoneAlert", alert=message_alert(2)).expect_message(COMPUTER, message_alert(2))
    unshared = phone_scenario("phone-alerts-a-kind-that-is-not-shared-is-not-sent", "With messageEventsShared false, messages are not sent and calls are", switches={"calls": True, "answer": True, "messages": False, "textReplies": False})
    subscribe(unshared).local("phoneAlert", alert=message_alert(1)).expect(COMPUTER, noMessage=True)
    unshared.local("phoneAlert", alert=missed_call(2)).expect_message(COMPUTER, missed_call(2))
    live_only = phone_scenario("phone-alerts-ringing-is-sent-live-only", "A ringing call is never sent again on the next session, a missed call is until it is acknowledged")
    subscribe(live_only).local("phoneAlert", alert=ringing_call(1)).expect_message(COMPUTER, ringing_call(1))
    live_only.local("phoneAlert", alert=missed_call(2)).expect_message(COMPUTER, missed_call(2))
    reopened(live_only)
    subscribe(live_only).expect_message(COMPUTER, missed_call(2)).expect(COMPUTER, noMessage=True)
    return [before, disabled, unshared, live_only]


def queue_cases():
    kept = phone_scenario("phone-alerts-kept-alerts-are-sent-again-on-the-next-session", "Unacknowledged alerts are sent again in order on the next session, before live ones")
    subscribe(kept)
    kept.local("phoneAlert", alert=message_alert(1)).expect_message(COMPUTER, message_alert(1))
    kept.local("phoneAlert", alert=missed_call(2)).expect_message(COMPUTER, missed_call(2))
    reopened(kept)
    subscribe(kept).expect_message(COMPUTER, message_alert(1)).expect_message(COMPUTER, missed_call(2))
    kept.send(COMPUTER, variant("phoneAlertAcknowledgement", {"alertIdentifier": alert_identifier(1)}))
    kept.send(COMPUTER, variant("phoneAlertAcknowledgement", {"alertIdentifier": alert_identifier(2)}))
    reopened(kept)
    subscribe(kept).expect(COMPUTER, noMessage=True)
    overflow = phone_scenario("phone-alerts-the-51st-alert-drops-the-oldest", "The 51st unacknowledged alert drops the oldest: the next session gets alerts 2 to 51 in order")
    subscribe(overflow)
    for number in range(1, QUEUE_LIMIT + 2):
        overflow.local("phoneAlert", alert=message_alert(number)).expect_message(COMPUTER, message_alert(number))
    reopened(overflow)
    subscribe(overflow)
    for number in range(2, QUEUE_LIMIT + 2):
        overflow.expect_message(COMPUTER, message_alert(number))
    overflow.expect(COMPUTER, noMessage=True)
    old = phone_scenario("phone-alerts-an-alert-older-than-10-minutes-is-dropped", "An alert that has been unacknowledged for exactly 10 minutes is not sent again; one that is 1 second younger is", test_clock=True)
    subscribe(old)
    old.local("phoneAlert", alert=message_alert(1)).expect_message(COMPUTER, message_alert(1))
    old.local("advanceTestClock", milliseconds=1000).local("phoneAlert", alert=message_alert(2)).expect_message(COMPUTER, message_alert(2))
    old.local("advanceTestClock", milliseconds=KEEP_MILLISECONDS - 1000)
    reopened(old)
    subscribe(old).expect_message(COMPUTER, message_alert(2)).expect(COMPUTER, noMessage=True)
    dropped = phone_scenario("phone-alerts-a-disabled-subscription-drops-the-queue", "A subscription with enabled false drops the queued alerts of that computer: a later enabled subscription sends none of them")
    subscribe(dropped).local("phoneAlert", alert=message_alert(1)).expect_message(COMPUTER, message_alert(1))
    subscribe(dropped, UNSUBSCRIBED)
    subscribe(dropped).expect(COMPUTER, noMessage=True).expect(localState={"phoneAlertQueue": {"peer": COMPUTER, "count": 0}})
    switched = phone_scenario("phone-alerts-turning-the-switch-off-drops-the-queue", "Turning the Messages switch off drops the queued messages but keeps queued missed calls")
    subscribe(switched).local("phoneAlert", alert=message_alert(1)).expect_message(COMPUTER, message_alert(1))
    switched.local("phoneAlert", alert=missed_call(2)).expect_message(COMPUTER, missed_call(2))
    switched.change_switches(messages=False)
    reopened(switched)
    subscribe(switched).expect_message(COMPUTER, missed_call(2)).expect(COMPUTER, noMessage=True)
    return [kept, overflow, old, dropped, switched]


def call_command(command, number, text=None):
    return variant("callCommand", {"callIdentifier": alert_identifier(number), "command": command, **({"messageText": text} if text else {})})


def command_result(command, number, outcome):
    return variant("callCommandResult", {"callIdentifier": alert_identifier(number), "command": command, "outcome": outcome})


def send_command(scenario, command, number, outcome, text=None):
    return scenario.send(COMPUTER, call_command(command, number, text)).expect_message(COMPUTER, command_result(command, number, outcome))


def reported(scenario, alert):
    return scenario.local("phoneAlert", alert=alert).expect_message(COMPUTER, alert)


def command_cases():
    unsupported = phone_scenario("phone-alerts-a-command-outside-the-allowed-list-is-unsupported", "A callCommand that callCommandsAllowed does not list is answered with outcome unsupported, before the call is looked at: the call is ringing and the answer is still unsupported", switches={"calls": True, "answer": False, "messages": False, "textReplies": False})
    reported(subscribe(unsupported), ringing_call(1))
    send_command(unsupported, "answer", 1, "unsupported")
    needs_ringing = phone_scenario("phone-alerts-answer-and-decline-need-a-ringing-call", "Answer and decline are carried out for a call that is ringing now; for a call that is not ringing any more, and for an unknown call, the outcome is failed")
    subscribe(needs_ringing)
    reported(needs_ringing, ringing_call(1))
    send_command(needs_ringing, "answer", 1, "done")
    reported(needs_ringing, ringing_call(2))
    send_command(needs_ringing, "decline", 2, "done")
    reported(needs_ringing, ringing_call(3))
    reported(needs_ringing, missed_call(3))
    send_command(needs_ringing, "answer", 3, "failed")
    send_command(needs_ringing, "decline", 3, "failed")
    send_command(needs_ringing, "answer", 9, "failed")
    reply = phone_scenario("phone-alerts-sms-reply-is-a-call-command", "A callCommand replyWithMessage is refused with unsupported while the Text replies switch is off, even for a reported call, and carried out after the user turns it on", switches={**SWITCHES_ON, "textReplies": False})
    reported(subscribe(reply), missed_call(1))
    send_command(reply, "replyWithMessage", 1, "unsupported", "On my way")
    reply.change_switches(textReplies=True)
    send_command(reply, "replyWithMessage", 1, "done", "On my way")
    on_this_session = phone_scenario("phone-alerts-a-reply-needs-a-call-reported-on-this-session", "A reply is carried out for a call in any state that the phone reported on this session, a missed call included, and fails for an unknown call and for a ringing call that the next session never reported")
    subscribe(on_this_session)
    send_command(on_this_session, "replyWithMessage", 9, "failed", "On my way")
    reported(on_this_session, ringing_call(1))
    send_command(on_this_session, "replyWithMessage", 1, "done", "On my way")
    reported(on_this_session, missed_call(2))
    send_command(on_this_session, "replyWithMessage", 2, "done", "On my way")
    reopened(on_this_session)
    subscribe(on_this_session).expect_message(COMPUTER, missed_call(2))
    send_command(on_this_session, "replyWithMessage", 1, "failed", "On my way")
    send_command(on_this_session, "replyWithMessage", 2, "done", "On my way")
    offered = Scenario("phone-alerts-an-offer-trusted-computer-gets-no-alerts-and-no-call-action-on-its-control-session", "A computer that the phone trusts only from an incoming offer sends phoneAlertSubscription and a callCommand answer on its control session while a call rings: each is unexpectedMessage, the phone sends no alert and carries out no call action", phone_setup(trustStore=[{"peer": COMPUTER, "source": "incomingOffer"}]))
    offered.connect(COMPUTER, "control")
    offered.local("phoneAlert", alert=ringing_call(1)).expect(COMPUTER, noMessage=True)
    offered.send(COMPUTER, SUBSCRIBED).expect_error(COMPUTER, "unexpectedMessage")
    offered.send(COMPUTER, call_command("answer", 1)).expect_error(COMPUTER, "unexpectedMessage")
    offered.expect(COMPUTER, noMessage=True).expect(localState={"phoneCallActions": {"count": 0}})
    no_calls = Scenario("phone-alerts-call-command-to-a-device-without-call-events", "A callCommand sent to a device that does not announce callEvents is answered with error callUnsupported", computer_setup(PHONE, capabilities=["transfer", "clipboard", "presence"]))
    no_calls.connect(PHONE, "presence", capabilities=["transfer", "presence"])
    no_calls.send(PHONE, variant("callCommand", {"command": "answer"})).expect_error(PHONE, "callUnsupported")
    future = phone_scenario("phone-alerts-a-later-message-type-is-unsupported", "A message type that version 1 does not define, such as the later reply to a text message of section 12, is answered with unsupportedMessageType")
    future.send(COMPUTER, {"type": "phoneMessageReply", "messageIdentifier": alert_identifier(1), "messageText": "On my way"}).expect_error(COMPUTER, "unsupportedMessageType")
    return [unsupported, needs_ringing, reply, on_this_session, offered, no_calls, future]


def computer_setup(*phones, alert_devices=None, **changes):
    return {"deviceRole": "computer", "visibility": "everyone", "trustStore": [{"peer": label, "source": "pairing"} for label in phones], "peers": [peer_identity(label) for label in phones], "alertDevices": alert_devices or {label: True for label in phones}, **changes}


def computer_cases():
    sub = Scenario("phone-alerts-computer-subscribes-to-a-phone-that-announces-events", "A computer sends phoneAlertSubscription after the deviceHello exchange to a peer that announces callEvents or messageEvents, and none to a peer that announces neither", computer_setup(PHONE, SECOND_PHONE))
    sub.connect(PHONE, "presence", capabilities=["transfer", "presence", "callEvents"]).expect_message(PHONE, SUBSCRIBED)
    sub.connect(SECOND_PHONE, "presence", capabilities=["transfer", "presence"]).expect(SECOND_PHONE, noMessage=True)
    changed = Scenario("phone-alerts-computer-sends-the-subscription-again-when-the-setting-changes", "Changing the Phone alerts setting for a phone sends a new subscription on its session", computer_setup(PHONE))
    changed.connect(PHONE, "presence", capabilities=["transfer", "presence", "messageEvents"]).expect_message(PHONE, SUBSCRIBED)
    changed.local("setAlertDevice", peer=PHONE, enabled=False).expect_message(PHONE, UNSUBSCRIBED)
    changed.local("setAlertDevice", peer=PHONE, enabled=True).expect_message(PHONE, SUBSCRIBED)
    off_phone = Scenario("phone-alerts-computer-never-enables-a-phone-outside-the-alert-list", "A phone that the alert-device list leaves out gets enabled false", computer_setup(PHONE, SECOND_PHONE, alert_devices={PHONE: True, SECOND_PHONE: False}))
    off_phone.connect(PHONE, "presence", capabilities=["presence", "callEvents"]).expect_message(PHONE, SUBSCRIBED)
    off_phone.connect(SECOND_PHONE, "presence", capabilities=["presence", "callEvents"]).expect_message(SECOND_PHONE, UNSUBSCRIBED)
    ack = Scenario("phone-alerts-computer-acknowledges-each-copy-and-records-one", "A repeated phoneMessage is acknowledged again and recorded once", computer_setup(PHONE))
    ack.connect(PHONE, "presence", capabilities=["presence", "messageEvents"]).expect_message(PHONE, SUBSCRIBED)
    for _ in range(2):
        ack.send(PHONE, message_alert(1)).expect_message(PHONE, variant("phoneAlertAcknowledgement", {"alertIdentifier": alert_identifier(1)}))
    ack.expect(localState={"alertHistory": {"count": 1}})
    ack.send(PHONE, missed_call(2)).expect_message(PHONE, variant("phoneAlertAcknowledgement", {"alertIdentifier": alert_identifier(2)}))
    ack.send(PHONE, ringing_call(3)).expect(PHONE, noMessage=True)
    two = Scenario("phone-alerts-two-phones-with-the-same-identifier-are-two-alerts", "Alerts are keyed by the phone's fingerprint and the identifier: the same identifier from two phones makes two alerts, both acknowledged", computer_setup(PHONE, SECOND_PHONE))
    for label in (PHONE, SECOND_PHONE):
        two.connect(label, "presence", capabilities=["presence", "messageEvents"]).expect_message(label, SUBSCRIBED)
    for label in (PHONE, SECOND_PHONE):
        two.send(label, message_alert(1)).expect_message(label, variant("phoneAlertAcknowledgement", {"alertIdentifier": alert_identifier(1)}))
    two.expect(localState={"alertHistory": {"count": 2, "peers": [PHONE, SECOND_PHONE]}})
    malformed = Scenario("phone-alerts-a-malformed-alert-is-not-acknowledged", "A phoneMessage without textTruncated is malformedMessage and gets no acknowledgement", computer_setup(PHONE))
    broken = {key: value for key, value in message_alert(1).items() if key != "textTruncated"}
    malformed.connect(PHONE, "presence", capabilities=["presence", "messageEvents"]).expect_message(PHONE, SUBSCRIBED)
    malformed.send(PHONE, broken).expect_error(PHONE, "malformedMessage").expect(PHONE, noMessage=True).expect(localState={"alertHistory": {"count": 0}})
    return [sub, changed, off_phone, ack, two, malformed]


def phone_alert_scenarios():
    return [*sending_cases(), *queue_cases(), *command_cases(), *computer_cases()]
