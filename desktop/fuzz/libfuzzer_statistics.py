from dataclasses import dataclass

STATISTIC_PREFIX = "stat::"


@dataclass(frozen=True)
class FuzzRunSummary:
    target_name: str
    executed_unit_count: int
    duration_seconds: int
    new_unit_count: int
    finding_count: int
    exit_status: int

    @property
    def has_failed(self):
        return self.finding_count > 0 or self.exit_status != 0 or self.executed_unit_count == 0

    def as_line(self):
        return (
            f"{self.target_name}: executions={self.executed_unit_count} duration={self.duration_seconds}s "
            f"new_units={self.new_unit_count} findings={self.finding_count} exit_status={self.exit_status}"
        )


def final_statistics(log_text):
    statistics = {}
    for line in log_text.splitlines():
        if not line.startswith(STATISTIC_PREFIX):
            continue
        name, _, value = line[len(STATISTIC_PREFIX):].partition(":")
        statistics[name.strip()] = value.strip()
    return statistics


def integer_statistic(statistics, name):
    text = statistics.get(name, "0")
    return int(text) if text.isdigit() else 0
