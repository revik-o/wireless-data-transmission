from dataclasses import dataclass, field

LINUX_PLATFORM = "linux"
WINDOWS_PLATFORM = "windows"
SUPPORTED_PLATFORMS = (LINUX_PLATFORM, WINDOWS_PLATFORM)
WINDOW_CREATED_MARK = "windowCreated"
WINDOW_SHOWN_MARK = "windowShown"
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
    platform_marks: dict[str, str] = field(default_factory=dict)

    def end_mark(self, platform: str) -> str:
        if platform not in SUPPORTED_PLATFORMS:
            raise ValueError(f"unknown platform {platform}")
        return self.platform_marks.get(platform, self.mark)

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
        mark=WINDOW_CREATED_MARK,
        platform_marks={LINUX_PLATFORM: WINDOW_SHOWN_MARK},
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
