import argparse
import collections
import sys
from pathlib import Path

GENERATOR_DIRECTORY = Path(__file__).resolve().parent
REPOSITORY = GENERATOR_DIRECTORY.parents[1]
sys.path.insert(0, str(GENERATOR_DIRECTORY))

from official_vector_checks import verify_official_vectors
from protocol_revision import read_protocol_revision
from sas_worked_example import verify_worked_example
from schema_validator import SchemaLibrary
from transition_completeness import table_problems, transcription_problems
from transition_tables import load_tables
from vector_catalog import build_documents
from vector_output import rendered_files, stale_problems, write_files


def case_counts(documents):
    counts = collections.OrderedDict()
    for relative_path, document in sorted(documents.items()):
        folder = relative_path.split("/")[0]
        cases = document.get("cases", [document])
        valid = sum(1 for case in cases if case.get("expected") == "valid")
        total, previous_valid = counts.get(folder, (0, 0))
        counts[folder] = (total + len(cases), previous_valid + valid)
    return counts


def print_counts(documents, statistics):
    for folder, (total, valid) in case_counts(documents).items():
        print(f"{folder}: {total} cases, {valid} expected valid")
    invalid = [entry for entry in statistics if entry[1] != "valid"]
    by_schema = sum(1 for entry in invalid if entry[2])
    print(f"messages: {len(invalid)} invalid cases, {by_schema} rejected by the schema keywords alone, {len(invalid) - by_schema} by lexical, cross-field, size or type rules")


def verify_transition_tables(protocol_text):
    tables = load_tables()
    problems = table_problems(tables) + transcription_problems(tables, protocol_text)
    if problems:
        raise TransitionTableViolation("\n".join(problems))


class TransitionTableViolation(Exception):
    pass


def main(arguments):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--vectors", type=Path, default=REPOSITORY / "docs" / "protocol" / "vectors")
    parser.add_argument("--protocol", type=Path, default=REPOSITORY / "docs" / "protocol" / "PROTOCOL.md")
    parser.add_argument("--schemas", type=Path, default=REPOSITORY / "docs" / "protocol" / "schemas")
    options = parser.parse_args(arguments)
    verify_official_vectors()
    verify_transition_tables(options.protocol.read_text(encoding="utf-8"))
    verify_worked_example(options.protocol.read_text(encoding="utf-8"))
    library = SchemaLibrary(options.schemas)
    statistics = []
    documents = build_documents(library, statistics)
    files = rendered_files(documents, read_protocol_revision(options.protocol.read_text(encoding="utf-8")))
    print_counts(documents, statistics)
    if options.check:
        problems = stale_problems(options.vectors, files)
        print("\n".join(problems) if problems else "vector files are up to date")
        return 1 if problems else 0
    write_files(options.vectors, files)
    print(f"wrote {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
