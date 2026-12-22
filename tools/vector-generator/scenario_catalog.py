from scenario_builder import scenario_document
from scenario_clipboard_cases import clipboard_scenarios
from scenario_discovery_cases import discovery_scenarios

SCENARIO_SETS = (("discovery", discovery_scenarios), ("clipboard", clipboard_scenarios))


def build_scenarios():
    return {f"scenarios/{name}.json": scenario_document(name, builder()) for name, builder in SCENARIO_SETS}
