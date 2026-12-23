import json
from pathlib import Path

GENERATED_FOLDERS = ("messages", "qr", "paths", "sas", "trace", "discovery", "resume", "noise", "records", "digests", "reliability", "scenarios", "text")


def canonical_text(document):
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def stamped(document, protocol_revision):
    return {"protocolRevision": protocol_revision, "generatedBy": "tools/vector-generator/generate_vectors.py", **document}


def rendered_files(documents, protocol_revision):
    return {relative_path: canonical_text(stamped(document, protocol_revision)) for relative_path, document in documents.items()}


def write_files(root, files):
    for relative_path, text in files.items():
        target = Path(root) / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def stale_problems(root, files):
    root = Path(root)
    problems = []
    for relative_path, text in files.items():
        target = root / relative_path
        if not target.exists():
            problems.append(f"missing: {relative_path}")
        elif target.read_text(encoding="utf-8") != text:
            problems.append(f"stale: {relative_path}")
    for folder in GENERATED_FOLDERS:
        for target in sorted((root / folder).rglob("*.json")):
            relative_path = target.relative_to(root).as_posix()
            if relative_path not in files:
                problems.append(f"not generated any more: {relative_path}")
    return problems
