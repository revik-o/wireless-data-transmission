import json
from dataclasses import dataclass
from pathlib import Path

CONTENT_SECURITY_POLICY_VIOLATION_MARK = "contentSecurityPolicyViolation"


class StartupTraceError(Exception):
    pass


@dataclass(frozen=True, kw_only=True)
class StartupTraceEntry:
    mark: str
    monotonic_nanoseconds: int
    violated_directive: str | None = None
    blocked_resource: str | None = None
    revealed_by: str | None = None


@dataclass(frozen=True, kw_only=True)
class StartupTrace:
    entries: tuple[StartupTraceEntry, ...]

    @staticmethod
    def parse(text: str) -> "StartupTrace":
        entries = []
        for line_number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            entries.append(StartupTrace._parse_entry(line, line_number))
        return StartupTrace(entries=tuple(entries))

    @staticmethod
    def read(path: Path) -> "StartupTrace | None":
        try:
            return StartupTrace.parse(path.read_text(encoding="utf-8"))
        except (OSError, StartupTraceError):
            return None

    @staticmethod
    def _parse_entry(line: str, line_number: int) -> StartupTraceEntry:
        try:
            document = json.loads(line)
        except json.JSONDecodeError as failure:
            raise StartupTraceError(f"line {line_number} is not JSON: {failure}") from failure
        if not isinstance(document, dict):
            raise StartupTraceError(f"line {line_number} is not a JSON object")
        mark = document.get("mark")
        monotonic_nanoseconds = document.get("monotonicNanoseconds")
        if not isinstance(mark, str) or not isinstance(monotonic_nanoseconds, int) or isinstance(monotonic_nanoseconds, bool):
            raise StartupTraceError(f"line {line_number} lacks a text mark or an integer monotonicNanoseconds")
        return StartupTraceEntry(
            mark=mark,
            monotonic_nanoseconds=monotonic_nanoseconds,
            violated_directive=document.get("violatedDirective"),
            blocked_resource=document.get("blockedResource"),
            revealed_by=document.get("revealedBy"),
        )

    def first_entry(self, mark: str) -> StartupTraceEntry | None:
        for entry in self.entries:
            if entry.mark == mark:
                return entry
        return None

    def first_nanoseconds(self, mark: str) -> int | None:
        for entry in self.entries:
            if entry.mark == mark:
                return entry.monotonic_nanoseconds
        return None

    def has_mark(self, mark: str) -> bool:
        return self.first_nanoseconds(mark) is not None

    def violations(self) -> tuple[StartupTraceEntry, ...]:
        return tuple(entry for entry in self.entries if entry.mark == CONTENT_SECURITY_POLICY_VIOLATION_MARK)

    def mark_names(self) -> tuple[str, ...]:
        names = []
        for entry in self.entries:
            if entry.mark not in names:
                names.append(entry.mark)
        return tuple(names)
