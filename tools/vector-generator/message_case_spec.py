from json_text import Raw

VALID = "valid"
INVALID = None


def nested_objects(count):
    value = 1
    for _ in range(count):
        value = {"a": value}
    return value


def nested_arrays(count):
    value = 1
    for _ in range(count):
        value = [value]
    return value


def uuid_with(group, replacement):
    groups = "6f1c2a9e-5b7d-4e8f-9a0b-1c2d3e4f5a6b".split("-")
    groups[group] = replacement
    return "-".join(groups)


def spec(name, changes=None, expected=VALID, **options):
    return {"name": name, "changes": changes or {}, "expected": expected, "options": options}


def raw_number(text):
    return Raw(text)
