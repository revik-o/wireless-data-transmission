from message_bases import variant
from scenario_builder import Scenario, peer_identity
from scenario_phone_alert_cases import COMPUTER, PhoneScenario, alert_state, phone_setup

PEER = "remote device"
CAPABILITIES = ["transfer", "clipboard", "presence"]
BATTERY_STEP_POINTS = 5
FIRST_BATTERY = 80


def status(visibility="everyone", percent=FIRST_BATTERY, charging=False):
    return variant("presenceStatus", {"visibility": visibility, "batteryPercent": percent, "charging": charging})


def presence_setup(**changes):
    return {"deviceRole": "computer", "visibility": "everyone", "trustStore": [{"peer": PEER, "source": "pairing"}], "peers": [peer_identity(PEER)], "battery": {"percent": FIRST_BATTERY, "charging": False}, "capabilities": CAPABILITIES, **changes}


def battery_cases():
    scenario = Scenario("presence-status-battery-change-of-4-and-5-points", "presenceStatus is sent again only when the battery differs by 5 or more points from the value last sent on the session: 4 points give no message, 5 points give one, and the next 4 points from that value give none", presence_setup())
    scenario.open_presence(PEER)
    scenario.local("setBattery", percent=FIRST_BATTERY - BATTERY_STEP_POINTS + 1).expect(PEER, noMessage=True)
    scenario.local("setBattery", percent=FIRST_BATTERY - BATTERY_STEP_POINTS).expect_message(PEER, status(percent=FIRST_BATTERY - BATTERY_STEP_POINTS))
    scenario.local("setBattery", percent=FIRST_BATTERY - 2 * BATTERY_STEP_POINTS + 1).expect(PEER, noMessage=True)
    scenario.local("setBattery", percent=FIRST_BATTERY - 2 * BATTERY_STEP_POINTS).expect_message(PEER, status(percent=FIRST_BATTERY - 2 * BATTERY_STEP_POINTS))
    return scenario


def change_cases():
    visibility = Scenario("presence-status-visibility-and-charging-changes", "A change of visibility and a change of charging each send presenceStatus again, and nothing else does", presence_setup())
    visibility.open_presence(PEER).expect(PEER, noMessage=True)
    visibility.local("setVisibility", visibility="trustedOnly").expect_message(PEER, status("trustedOnly"))
    visibility.local("setBattery", percent=FIRST_BATTERY, charging=True).expect_message(PEER, status("trustedOnly", charging=True))
    visibility.local("setBattery", percent=FIRST_BATTERY, charging=True).expect(PEER, noMessage=True)
    capabilities = Scenario("presence-status-capabilities-update-only-on-a-change", "capabilitiesUpdate is sent only when the capabilities change: none after presenceStatus without a change, one after the change", presence_setup())
    capabilities.open_presence(PEER).expect(PEER, noMessage=True)
    capabilities.local("setCapabilities", capabilities=["transfer", "presence"]).expect_message(PEER, variant("capabilitiesUpdate", {"capabilities": ["transfer", "presence"]}))
    capabilities.local("setCapabilities", capabilities=["transfer", "presence"]).expect(PEER, noMessage=True)
    return [visibility, capabilities]


def phone_first_message_case():
    scenario = PhoneScenario("presence-status-is-the-first-message-before-the-alert-state", "The first message of a presence session is presenceStatus, before the phoneAlertState of the phone", phone_setup(battery={"percent": FIRST_BATTERY, "charging": False}))
    scenario.open_presence(COMPUTER)
    scenario.expect_message(COMPUTER, alert_state(scenario.switches))
    return scenario


def presence_status_scenarios():
    return [battery_cases(), *change_cases(), phone_first_message_case()]
