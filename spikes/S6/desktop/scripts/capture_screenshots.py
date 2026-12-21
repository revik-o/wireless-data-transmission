import argparse
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from input_drivers import FakeInputDriver
from scenario import LEFT, AppLog, Scenario

KEY_TAB = 15
BUTTON_WIDTH = 46
TITLE_BAR_HEIGHT = 40
PARKED_POINTER = (3, 3)


def maximize_button_center(variant, width):
    if variant == "left":
        return 2 * BUTTON_WIDTH + BUTTON_WIDTH // 2
    return width - BUTTON_WIDTH - BUTTON_WIDTH // 2


def close_button_center(variant, width):
    if variant == "left":
        return BUTTON_WIDTH // 2
    return width - BUTTON_WIDTH // 2


def title_text_offset(variant):
    if variant == "left":
        return 3 * BUTTON_WIDTH + 100
    return 100


def capture(scenario, arguments, name):
    time.sleep(0.8)
    width, height, _ = scenario.window_size()
    full_path = os.path.join(arguments.scratch_directory, name + "-full.png")
    subprocess.run(arguments.screenshot_command.replace("{path}", full_path), shell=True, check=True, capture_output=True, timeout=60)
    target_path = os.path.join(arguments.output_directory, name + ".png")
    geometry = "%dx%d+%d+%d" % (width, height, scenario.origin[0], scenario.origin[1])
    subprocess.run(["convert", full_path, "-crop", geometry, "+repage", "-colors", "64", "-strip", target_path], check=True)
    print(name, geometry, os.path.getsize(target_path), flush=True)


def move_over(scenario, pointer_x, pointer_y):
    scenario.driver.run(["move", pointer_x - 15, pointer_y, "sleep", 150, "move", pointer_x - 5, pointer_y, "sleep", 150, "move", pointer_x, pointer_y, "sleep", 200, "move", pointer_x + 1, pointer_y + 1, "sleep", 500])


def park_pointer(scenario):
    scenario.driver.run(["move", PARKED_POINTER[0], PARKED_POINTER[1], "sleep", 300])


def run(arguments):
    log = AppLog(arguments.log)
    scenario = Scenario(FakeInputDriver(arguments.tool), log, os.path.join(arguments.scratch_directory, "capture-results.json"))
    if not log.wait_for("state"):
        return 2
    time.sleep(1.0)
    if scenario.probe_origin(640, 400) is None:
        return 3
    variant = arguments.variant
    prefix = "kde-" + variant

    park_pointer(scenario)
    capture(scenario, arguments, prefix + "-rest")

    width, _, _ = scenario.window_size()
    origin = scenario.origin
    move_over(scenario, origin[0] + maximize_button_center(variant, width), origin[1] + TITLE_BAR_HEIGHT // 2)
    capture(scenario, arguments, prefix + "-hover-maximize")
    move_over(scenario, origin[0] + close_button_center(variant, width), origin[1] + TITLE_BAR_HEIGHT // 2)
    capture(scenario, arguments, prefix + "-hover-close")

    title = (origin[0] + title_text_offset(variant), origin[1] + TITLE_BAR_HEIGHT // 2)
    scenario.driver.run(["move", title[0], title[1], "sleep", 150, "press", LEFT, "release", LEFT, "sleep", 80, "press", LEFT, "release", LEFT, "sleep", 1500])
    park_pointer(scenario)
    time.sleep(1.0)
    scenario.origin = (0, 0)
    capture(scenario, arguments, prefix + "-maximized")

    scenario.driver.run(["move", title_text_offset(variant), TITLE_BAR_HEIGHT // 2, "sleep", 150, "press", LEFT, "release", LEFT, "sleep", 80, "press", LEFT, "release", LEFT, "sleep", 1500])
    park_pointer(scenario)
    scenario.probe_origin(640, 400)
    origin = scenario.origin

    if variant == "default":
        title = (origin[0] + title_text_offset(variant), origin[1] + TITLE_BAR_HEIGHT // 2)
        scenario.driver.run(["move", title[0], title[1], "sleep", 200, "press", LEFT, "sleep", 100, "release", LEFT, "sleep", 300, "key-down", KEY_TAB, "key-up", KEY_TAB, "sleep", 200, "key-down", KEY_TAB, "key-up", KEY_TAB, "sleep", 400])
        park_pointer(scenario)
        capture(scenario, arguments, prefix + "-focus-visible")
    scenario.driver.close()
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--variant", choices=["default", "left"], required=True)
    parser.add_argument("--output-directory", required=True)
    parser.add_argument("--scratch-directory", required=True)
    parser.add_argument("--screenshot-command", required=True)
    return run(parser.parse_args())


sys.exit(main())
