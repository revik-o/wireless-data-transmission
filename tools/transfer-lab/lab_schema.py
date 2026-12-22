import re

TYPE_CHECKS = {
    "string": lambda value: isinstance(value, str),
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
    "number": lambda value: isinstance(value, (int, float)) and not isinstance(value, bool),
    "boolean": lambda value: isinstance(value, bool),
    "array": lambda value: isinstance(value, list),
    "object": lambda value: isinstance(value, dict),
}


def validate(instance, schema, path="$"):
    expected_type = schema.get("type")
    if expected_type and not TYPE_CHECKS[expected_type](instance):
        return [f"{path}: expected {expected_type}"]
    problems = []
    if "enum" in schema and instance not in schema["enum"]:
        problems.append(f"{path}: {instance!r} is not one of {schema['enum']}")
    if "minimum" in schema and instance < schema["minimum"]:
        problems.append(f"{path}: {instance} is below {schema['minimum']}")
    if "pattern" in schema and not re.fullmatch(schema["pattern"], instance):
        problems.append(f"{path}: {instance!r} does not match {schema['pattern']}")
    if expected_type == "array":
        item_schema = schema.get("items", {})
        for index, item in enumerate(instance):
            problems.extend(validate(item, item_schema, f"{path}[{index}]"))
    if expected_type == "object":
        problems.extend(validate_object(instance, schema, path))
    return problems


def validate_object(instance, schema, path):
    properties = schema.get("properties", {})
    problems = [f"{path}: missing {name}" for name in schema.get("required", []) if name not in instance]
    for name, value in instance.items():
        if name in properties:
            problems.extend(validate(value, properties[name], f"{path}.{name}"))
        elif schema.get("additionalProperties") is False:
            problems.append(f"{path}: unknown field {name}")
    return problems
