import json
from pathlib import Path

from lab_schema import validate

SCHEMA_DIRECTORY = Path(__file__).resolve().parent / "schemas"


class ScenarioError(Exception):
    pass


def load_schema(name):
    return json.loads((SCHEMA_DIRECTORY / name).read_text())


def load_scenario(path):
    path = Path(path)
    try:
        scenario = json.loads(path.read_text())
    except ValueError as error:
        raise ScenarioError(f"{path.name}: not valid JSON: {error}") from error
    problems = validate(scenario, load_schema("scenario.schema.json"))
    if not problems and scenario["scenarioIdentifier"] != path.stem:
        problems.append(f"scenarioIdentifier must equal the file name {path.stem}")
    if problems:
        raise ScenarioError(f"{path.name}: " + "; ".join(problems))
    return scenario


def load_suite(directory, suite):
    scenarios = [load_scenario(path) for path in sorted(Path(directory).glob("*.json"))]
    return [scenario for scenario in scenarios if suite in scenario["suites"]]
