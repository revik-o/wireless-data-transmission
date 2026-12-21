import subprocess
import sys

BACKDROP = (0xF2, 0xF2, 0xF2)
DARK_LIMIT = 0x30
STRIP_DISTANCES = range(1, 33)
EDGE_PIXEL_TOLERANCE = 2


def read_pixels(path):
    size = subprocess.run(["identify", "-format", "%w %h", path], capture_output=True, check=True, text=True).stdout.split()
    width, height = int(size[0]), int(size[1])
    raw = subprocess.run(["convert", path, "-depth", "8", "rgb:-"], capture_output=True, check=True).stdout
    return width, height, raw


def pixel(raw, width, column, row):
    offset = (row * width + column) * 3
    return (raw[offset], raw[offset + 1], raw[offset + 2])


def content_bounds(raw, width, height):
    columns, rows = [], []
    for row in range(0, height, 2):
        for column in range(0, width, 2):
            if max(pixel(raw, width, column, row)) < DARK_LIMIT:
                columns.append(column)
                rows.append(row)
    if not columns:
        return None
    return min(columns), min(rows), max(columns), max(rows)


def strips(raw, width, height, bounds):
    left, top, right, bottom = bounds
    middle_y = (top + bottom) // 2
    middle_x = (left + right) // 2
    result = {"left": [], "right": [], "bottom": []}
    for distance in STRIP_DISTANCES:
        if left - distance >= 0:
            result["left"].append(pixel(raw, width, left - distance, middle_y))
        if right + distance < width:
            result["right"].append(pixel(raw, width, right + distance, middle_y))
        if bottom + distance < height:
            result["bottom"].append(pixel(raw, width, middle_x, bottom + distance))
    return result


def main():
    label, path, expectation = sys.argv[1], sys.argv[2], sys.argv[3]
    width, height, raw = read_pixels(path)
    bounds = content_bounds(raw, width, height)
    if bounds is None:
        print(label, "no dark window content found")
        return 2
    found = {}
    for side, values in strips(raw, width, height, bounds).items():
        found[side] = len([value for value in values if value != BACKDROP])
    has_shadow = any(count > EDGE_PIXEL_TOLERANCE for count in found.values())
    verdict = "shadow or frame present" if has_shadow else "none"
    print(label, "content bounds", bounds, "non-backdrop pixels in the 32 px strips", found, "verdict", verdict, "expected", expectation)
    return 0 if has_shadow == (expectation == "shadow") else 1


sys.exit(main())
