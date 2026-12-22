import json
from pathlib import Path

RELEASE_POLICY_PATH = Path(__file__).resolve().parent / "release-policy.json"


def read_release_policy_section(section_name: str, release_policy_path: Path = RELEASE_POLICY_PATH) -> dict:
    return json.loads(release_policy_path.read_text(encoding="utf-8"))[section_name]
