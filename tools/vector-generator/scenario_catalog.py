from scenario_builder import scenario_document
from scenario_admission_cases import decision_deadline_cases, identity_generation_cases, token_admission_cases, token_expiry_cases, token_session_cases, unknown_limit_cases
from scenario_answer_cases import answer_scenarios
from scenario_binding_cases import initiator_binding_cases
from scenario_clipboard_cases import clipboard_scenarios
from scenario_clipboard_extra_cases import clipboard_extra_scenarios
from scenario_discovery_cases import discovery_scenarios
from scenario_discovery_moves_cases import discovery_move_scenarios
from scenario_discovery_parsing_cases import discovery_parsing_scenarios
from scenario_initiator_check_cases import initiator_check_cases
from scenario_listener_cases import listener_scenarios
from pairing_rules import PairingRules
from scenario_own_key_cases import own_key_scenarios
from scenario_pairing_cases import pairing_scenarios
from scenario_pairing_crossing_cases import crossing_scripts
from scenario_pairing_exchange_cases import exchange_scripts
from scenario_pairing_order_cases import order_scripts
from scenario_pairing_place_cases import place_scripts
from scenario_phone_alert_cases import phone_alert_scenarios
from scenario_presence_status_cases import presence_status_scenarios
from scenario_trust_cases import trust_scenarios

RULE_SETS = {"pairing-exchange": exchange_scripts, "pairing-order": order_scripts, "pairing-place": place_scripts, "pairing-crossing": crossing_scripts}


def rule_scenarios(scripts):
    built = scripts(PairingRules())
    misused = [f"{script.scenario.name}: {script.device.misuses[0]}" for script in built if script.device.misuses]
    if misused:
        raise ScriptMisusesTheDevice("\n".join(misused))
    return [script.scenario for script in built]


class ScriptMisusesTheDevice(Exception):
    pass


SCENARIO_SETS = (("discovery", lambda library: [*discovery_scenarios(), *discovery_move_scenarios(), *discovery_parsing_scenarios(library)]), ("clipboard", lambda _: [*clipboard_scenarios(), *clipboard_extra_scenarios()]), ("pairing", lambda _: [*pairing_scenarios(), *initiator_check_cases(), *token_expiry_cases(), *token_admission_cases(), *token_session_cases()]), ("trust", lambda _: [*trust_scenarios(), *unknown_limit_cases(), *identity_generation_cases(), *listener_scenarios(), *initiator_binding_cases(), *decision_deadline_cases()]), ("phoneAlerts", lambda _: [*phone_alert_scenarios(), *presence_status_scenarios()]), ("answers", lambda _: answer_scenarios()), *((name, lambda _, scripts=scripts: rule_scenarios(scripts)) for name, scripts in RULE_SETS.items()), ("own-key", lambda _: own_key_scenarios()))


def build_scenarios(library):
    return {f"scenarios/{name}.json": scenario_document(name, builder(library)) for name, builder in SCENARIO_SETS}
