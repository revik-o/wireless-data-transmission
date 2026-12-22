import re

FIRST_REVISION_PATTERN = re.compile(r"^- (\d{4}-\d{2}-\d{2})(?:, ([^:(]+?))?\s*[(:]", re.MULTILINE)


def read_protocol_revision(protocol_text):
    history = protocol_text.split("## 13. Revision history", 1)[1]
    match = FIRST_REVISION_PATTERN.search(history)
    return match.group(1) if match.group(2) is None else f"{match.group(1)}, {match.group(2)}"
