from scenario_builder import scenario_document
from scenario_admission_cases import decision_deadline_cases, identity_generation_cases, token_admission_cases, token_expiry_cases, token_session_cases, unknown_limit_cases
from scenario_answer_cases import answer_scenarios
from scenario_binding_cases import initiator_binding_cases
from scenario_clipboard_cases import clipboard_scenarios
from scenario_clipboard_extra_cases import clipboard_extra_scenarios
from scenario_discovery_cases import discovery_scenarios
from scenario_discovery_moves_cases import discovery_move_scenarios
from scenario_initiator_check_cases import initiator_check_cases
from scenario_listener_cases import listener_scenarios
from scenario_pairing_cases import pairing_scenarios
from scenario_phone_alert_cases import phone_alert_scenarios
from scenario_presence_status_cases import presence_status_scenarios
from scenario_trust_cases import trust_scenarios

SCENARIO_SETS = (("discovery", lambda: [*discovery_scenarios(), *discovery_move_scenarios()]), ("clipboard", lambda: [*clipboard_scenarios(), *clipboard_extra_scenarios()]), ("pairing", lambda: [*pairing_scenarios(), *initiator_check_cases(), *token_expiry_cases(), *token_admission_cases(), *token_session_cases()]), ("trust", lambda: [*trust_scenarios(), *unknown_limit_cases(), *identity_generation_cases(), *listener_scenarios(), *initiator_binding_cases(), *decision_deadline_cases()]), ("phoneAlerts", lambda: [*phone_alert_scenarios(), *presence_status_scenarios()]), ("answers", answer_scenarios))


def build_scenarios():
    return {f"scenarios/{name}.json": scenario_document(name, builder()) for name, builder in SCENARIO_SETS}
