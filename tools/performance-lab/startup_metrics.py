from dataclasses import dataclass

FIRST_CONTENTFUL_PAINT_MARK = "firstContentfulPaint"
MAIN_INTERFACE_INTERACTIVE_MARK = "mainInterfaceInteractive"
NANOSECONDS_PER_MILLISECOND = 1_000_000
FADE_MILLISECONDS = 150
LIGHT_FRAME_BUDGET = 0


@dataclass(frozen=True, kw_only=True)
class StartupMetric:
    identifier: str
    description: str
    mark: str
    warm_budget_milliseconds: int
    cold_budget_milliseconds: int

    def budget_milliseconds(self, start_kind: str) -> int:
        if start_kind == "warm":
            return self.warm_budget_milliseconds
        if start_kind == "cold":
            return self.cold_budget_milliseconds
        raise ValueError(f"unknown start kind {start_kind}")


STARTUP_METRICS = (
    StartupMetric(
        identifier="DS1",
        description="Time to window",
        mark="windowCreated",
        warm_budget_milliseconds=200,
        cold_budget_milliseconds=600,
    ),
    StartupMetric(
        identifier="DS2",
        description="Time to first splash frame",
        mark=FIRST_CONTENTFUL_PAINT_MARK,
        warm_budget_milliseconds=400,
        cold_budget_milliseconds=1200,
    ),
    StartupMetric(
        identifier="DS3",
        description="Time to window controls",
        mark="titleBarRendered",
        warm_budget_milliseconds=700,
        cold_budget_milliseconds=1800,
    ),
    StartupMetric(
        identifier="DS4",
        description="Time to interactive main UI",
        mark=MAIN_INTERFACE_INTERACTIVE_MARK,
        warm_budget_milliseconds=1000,
        cold_budget_milliseconds=2500,
    ),
)
