import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from input_drivers import FakeInputDriver, MutterRemoteDesktopDriver, XTestDriver

LEFT = 272
RIGHT = 273
KEY_LEFTMETA = 125
KEY_LEFT = 105
KEY_RIGHT = 106
KEY_UP = 103
KEY_PAGEUP = 104


class AppLog:
    def __init__(self, path):
        self.path = path

    def events(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path) as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def wait_for(self, kind, timeout=20.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            if any(event["kind"] == kind for event in self.events()):
                return True
            time.sleep(0.2)
        return False


class Scenario:
    def __init__(self, driver, log, results_path):
        self.driver = driver
        self.log = log
        self.results = []
        self.results_path = results_path
        self.origin = None

    def window_size(self):
        states = [event for event in self.log.events() if event["kind"] == "state"]
        detail = states[-1]["detail"]
        return detail["width"], detail["height"], detail["isMaximized"]

    def probe_origin(self, around_x=640, around_y=400):
        candidates = [(around_x, around_y), (640, 300), (320, 300), (960, 300), (640, 200), (200, 200)]
        for center_x, center_y in candidates:
            before = len(self.log.events())
            self.driver.run(["move", center_x - 20, center_y - 20, "sleep", 150, "move", center_x, center_y, "sleep", 250, "move", center_x + 3, center_y + 3, "sleep", 350])
            pointers = [event for event in self.log.events()[before:] if event["kind"] == "pointer"]
            if pointers:
                detail = pointers[-1]["detail"]
                self.origin = (center_x + 3 - detail["clientX"], center_y + 3 - detail["clientY"])
                return self.origin
        return None

    def run_step(self, name, steps, settle=0.8, note=""):
        before = len(self.log.events())
        started = time.time()
        error = None
        try:
            self.driver.run(steps)
        except Exception as failure:
            error = str(failure)
        time.sleep(settle)
        events = self.log.events()[before:]
        compact = [
            {"kind": event["kind"], **{key: value for key, value in event["detail"].items() if key != "resolved"}}
            for event in events
            if event["kind"] not in ("pointer", "moved", "focus") or name.startswith("probe")
        ]
        focus = [event["detail"].get("focused") for event in events if event["kind"] == "focus"]
        moved_count = sum(1 for event in events if event["kind"] == "moved")
        states = [event["detail"] for event in self.log.events() if event["kind"] == "state"]
        final_state = {key: states[-1][key] for key in ("width", "height", "isMaximized", "maximizeLabel")} if states else None
        entry = {"finalState": final_state, "step": name, "note": note, "error": error, "seconds": round(time.time() - started, 2), "movedEvents": moved_count, "focusChanges": focus, "events": compact}
        self.results.append(entry)
        print(json.dumps(entry), flush=True)
        return events

    def drag(self, start, points, hold=400):
        steps = ["move", start[0], start[1], "sleep", 200, "press", LEFT, "sleep", 120]
        for point in points:
            steps += ["move", point[0], point[1], "sleep", 60]
        steps += ["sleep", hold, "release", LEFT, "sleep", 200]
        return steps

    def title_at(self, screen_x, around_x, around_y):
        self.probe_origin(around_x, around_y)
        return (screen_x, self.origin[1] + 20)

    def title_point(self, offset_x=300):
        return (self.origin[0] + offset_x, self.origin[1] + 20)

    def interpolate(self, start, end, count=10):
        return [(round(start[0] + (end[0] - start[0]) * index / count), round(start[1] + (end[1] - start[1]) * index / count)) for index in range(1, count + 1)]

    def finish(self):
        with open(self.results_path, "w") as handle:
            json.dump(self.results, handle, indent=1)


def run_scenario(arguments):
    log = AppLog(arguments.log)
    if arguments.driver == "kwin":
        driver = FakeInputDriver(arguments.tool)
    elif arguments.driver == "xtest":
        driver = XTestDriver(arguments.display)
    else:
        driver = MutterRemoteDesktopDriver(arguments.screen_width, arguments.screen_height)
    scenario = Scenario(driver, log, arguments.results)
    width_screen, height_screen = arguments.screen_width, arguments.screen_height
    if not log.wait_for("state"):
        print("app did not start", flush=True)
        return 2
    time.sleep(arguments.startup_delay)
    origin = scenario.probe_origin(width_screen // 2, height_screen // 2)
    scenario.run_step("probe-origin", [], note="origin=%s" % (origin,))
    if origin is None:
        scenario.finish()
        return 3
    width, height, _ = scenario.window_size()
    if arguments.screenshot_command:
        screenshot_path = os.path.splitext(arguments.results)[0] + "-initial.png"
        completed = subprocess.run(arguments.screenshot_command.replace("{path}", screenshot_path), shell=True, capture_output=True, text=True, timeout=60)
        scenario.run_step("screenshot-initial", [], note="path=%s origin=%s size=%sx%s exit=%s %s" % (screenshot_path, origin, width, height, completed.returncode, completed.stderr[-200:]))

    title = scenario.title_point()
    target = (title[0] + 100, title[1] + 60)
    scenario.run_step("move-first-try", scenario.drag(title, scenario.interpolate(title, target)), note="first drag right after start; expect origin moves by (100,60)")
    new_origin = scenario.probe_origin(width_screen // 2 + 100, height_screen // 2 + 100)
    scenario.run_step("probe-after-move", [], note="origin=%s moved_by=%s" % (new_origin, None if new_origin is None else (new_origin[0] - origin[0], new_origin[1] - origin[1])))

    width, height, _ = scenario.window_size()
    corner = (scenario.origin[0] + width - 3, scenario.origin[1] + height - 3)
    scenario.run_step("resize-south-east-handle", scenario.drag(corner, scenario.interpolate(corner, (corner[0] + 100, corner[1] + 60), 8)), settle=1.2, note="size before %sx%s" % (width, height))
    scenario.probe_origin(width_screen // 2, height_screen // 2)
    edge = (scenario.origin[0] + 2, scenario.origin[1] + 300)
    scenario.run_step("resize-west-handle", scenario.drag(edge, scenario.interpolate(edge, (edge[0] + 60, edge[1]), 6)), settle=1.2)

    scenario.probe_origin(width_screen // 2, height_screen // 2)
    title = scenario.title_point()
    scenario.run_step("right-click-title", ["move", title[0], title[1], "sleep", 200, "press", RIGHT, "sleep", 100, "release", RIGHT, "sleep", 600], settle=1.0)
    scenario.run_step("escape-menu", ["key-down", 1, "key-up", 1, "sleep", 300], settle=0.5)

    scenario.probe_origin(width_screen // 2, height_screen // 2)
    title = scenario.title_point()
    scenario.run_step("double-click-title", ["move", title[0], title[1], "sleep", 150, "press", LEFT, "release", LEFT, "sleep", 80, "press", LEFT, "release", LEFT, "sleep", 200], settle=1.5)
    maximized_title = scenario.title_at(width_screen // 2, width_screen // 2, height_screen // 2)
    scenario.run_step("double-click-title-again", ["move", maximized_title[0], maximized_title[1], "sleep", 200, "press", LEFT, "release", LEFT, "sleep", 80, "press", LEFT, "release", LEFT, "sleep", 200], settle=1.5)

    scenario.probe_origin(width_screen // 2, height_screen // 2)
    title = scenario.title_point()
    top = (title[0], 0)
    scenario.run_step("drag-to-top-edge-maximizes", scenario.drag(title, scenario.interpolate(title, top, 12), hold=700), settle=1.5)
    maximized_title = scenario.title_at(width_screen // 2, width_screen // 2, height_screen // 2)
    scenario.run_step("restore-by-dragging-down-from-maximized", scenario.drag(maximized_title, scenario.interpolate(maximized_title, (width_screen // 2, 300), 10)), settle=1.5)
    scenario.probe_origin(width_screen // 2, height_screen // 2)
    title = scenario.title_point()
    scenario.run_step("drag-to-left-edge-tiles", scenario.drag(title, scenario.interpolate(title, (0, height_screen // 2), 12), hold=700), settle=1.5)
    tiled_title = scenario.title_at(width_screen // 4, width_screen // 4, height_screen // 2)
    scenario.run_step("restore-after-left-tile", scenario.drag(tiled_title, scenario.interpolate(tiled_title, (width_screen // 2, 300), 10)), settle=1.5)
    scenario.probe_origin(width_screen // 2, height_screen // 2)
    title = scenario.title_point()
    scenario.run_step("drag-to-right-edge-tiles", scenario.drag(title, scenario.interpolate(title, (width_screen - 1, height_screen // 2), 12), hold=700), settle=1.5)
    tiled_title = scenario.title_at(width_screen * 3 // 4, width_screen * 3 // 4, height_screen // 2)
    scenario.run_step("restore-after-right-tile", scenario.drag(tiled_title, scenario.interpolate(tiled_title, (width_screen // 2, 300), 10)), settle=1.5)

    for name, keys in (("system-maximize-keys", arguments.maximize_keys), ("system-restore-keys", arguments.unmaximize_keys or arguments.maximize_keys), ("system-tile-left-keys", arguments.tile_left_keys), ("system-restore-from-tile-keys", arguments.restore_keys)):
        if not keys:
            continue
        steps = []
        for key in keys:
            steps += ["key-down", key, "sleep", 60]
        for key in reversed(keys):
            steps += ["key-up", key, "sleep", 60]
        scenario.run_step(name, steps + ["sleep", 500], settle=1.5)

    scenario.finish()
    driver.close()
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--driver", choices=["kwin", "xtest", "mutter"], required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--tool")
    parser.add_argument("--display")
    parser.add_argument("--screen-width", type=int, default=1280)
    parser.add_argument("--screen-height", type=int, default=800)
    parser.add_argument("--maximize-keys", type=int, nargs="*", default=[])
    parser.add_argument("--tile-left-keys", type=int, nargs="*", default=[])
    parser.add_argument("--screenshot-command")
    parser.add_argument("--startup-delay", type=float, default=1.0)
    parser.add_argument("--unmaximize-keys", type=int, nargs="*", default=[])
    parser.add_argument("--restore-keys", type=int, nargs="*", default=[])
    return run_scenario(parser.parse_args())


if __name__ == "__main__":
    sys.exit(main())
