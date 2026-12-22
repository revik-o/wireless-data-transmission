import json
from pathlib import Path

TABLES_PATH = Path(__file__).resolve().parent / "transition_tables.json"
ANY_INPUT = "*"
ANY_OUTPUT = "anyOutput"
SAME_STATE = "same"
ANY_STATE = "*"
QUANTIFIERS = ("?", "*", "+")


def load_tables(path=TABLES_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def split_action(action):
    name, _, argument = action.partition(":")
    return name, argument


def split_item(item):
    quantifier = item[-1] if item[-1] in QUANTIFIERS else ""
    return (item[:-1] if quantifier else item), quantifier


def row_branches(row):
    if "branches" in row:
        return row["branches"]
    return [{"guard": row.get("guard"), "actions": [], "next": row["next"]}]


def row_action_lists(row):
    return [list(row.get("actions", [])) + list(branch["actions"]) for branch in row_branches(row)]


def next_states(branch):
    value = branch["next"]
    return value if isinstance(value, list) else [value]


def all_states(role):
    return [role["initialState"], *role["states"], *role["terminalStates"]]


def matching_rows(role, state, input_name):
    return [row for row in role["rows"] if state in row["states"] and (input_name in row["inputs"] or ANY_INPUT in row["inputs"])]


def ignored_reason(role, state, input_name):
    return next((entry["reason"] for entry in role["ignoredPairs"] if state in entry["states"] and input_name in entry["inputs"]), None)


def is_ignored(role, state, input_name):
    return ignored_reason(role, state, input_name) is not None


def required_pairs(role):
    inputs = [name for name in role["inputs"] if name != "started"]
    pairs = [(state, name) for state in role["states"] for name in inputs]
    return [(role["initialState"], "started")] + pairs
