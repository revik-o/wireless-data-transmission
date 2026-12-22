import json
import re
from pathlib import Path

ANNOTATION_KEYWORDS = frozenset({"$schema", "$id", "$defs", "title"})
CUSTOM_KEYWORDS = frozenset({"minimumUtf8ByteLength", "maximumUtf8ByteLength"})
STANDARD_KEYWORDS = frozenset({
    "$ref", "type", "const", "enum", "minimum", "maximum", "pattern", "minLength", "maxLength", "required",
    "properties", "additionalProperties", "items", "prefixItems", "minItems", "maxItems", "uniqueItems",
    "allOf", "anyOf", "if", "then", "else", "not",
})
SUPPORTED_KEYWORDS = ANNOTATION_KEYWORDS | CUSTOM_KEYWORDS | STANDARD_KEYWORDS


class UnsupportedKeyword(Exception):
    pass


def is_integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


TYPE_CHECKS = {
    "string": lambda value: isinstance(value, str),
    "integer": is_integer,
    "boolean": lambda value: isinstance(value, bool),
    "array": lambda value: isinstance(value, list),
    "object": lambda value: isinstance(value, dict),
}


def same_value(first, second):
    return type(first) is type(second) and first == second


def anchored_pattern(pattern):
    if "$" in pattern[:-1]:
        raise UnsupportedKeyword(f"pattern with an inner end anchor: {pattern}")
    return pattern[:-1] + r"\Z" if pattern.endswith("$") else pattern


class SchemaLibrary:
    def __init__(self, directory):
        self.documents = {path.name: json.loads(path.read_text()) for path in sorted(Path(directory).glob("*.schema.json"))}

    def resolve(self, reference, document_name):
        name, _, fragment = reference.partition("#")
        target_name = name or document_name
        node = self.documents[target_name]
        for step in [step for step in fragment.split("/") if step]:
            node = node[step]
        return node, target_name

    def problems(self, document_name, instance):
        return self.check(instance, self.documents[document_name], document_name, "$")

    def is_valid(self, document_name, instance):
        return not self.problems(document_name, instance)

    def check(self, instance, schema, document_name, path):
        unknown = set(schema) - SUPPORTED_KEYWORDS
        if unknown:
            raise UnsupportedKeyword(f"{document_name} {path}: {sorted(unknown)}")
        problems = []
        if "$ref" in schema:
            target, target_name = self.resolve(schema["$ref"], document_name)
            problems += self.check(instance, target, target_name, path)
        problems += self.check_scalar_rules(instance, schema, path)
        if isinstance(instance, dict):
            problems += self.check_object(instance, schema, document_name, path)
        if isinstance(instance, list):
            problems += self.check_array(instance, schema, document_name, path)
        return problems + self.check_combinators(instance, schema, document_name, path)

    def check_scalar_rules(self, instance, schema, path):
        problems = []
        expected_type = schema.get("type")
        if expected_type and not TYPE_CHECKS[expected_type](instance):
            return [f"{path}: expected {expected_type}"]
        if "const" in schema and not same_value(instance, schema["const"]):
            problems.append(f"{path}: not the constant {schema['const']!r}")
        if "enum" in schema and not any(same_value(instance, member) for member in schema["enum"]):
            problems.append(f"{path}: {instance!r} is not in the enumeration")
        if is_integer(instance):
            problems += self.check_range(instance, schema, path)
        if isinstance(instance, str):
            problems += self.check_string(instance, schema, path)
        return problems

    def check_range(self, instance, schema, path):
        below = "minimum" in schema and instance < schema["minimum"]
        above = "maximum" in schema and instance > schema["maximum"]
        return [f"{path}: {instance} is outside the range"] if below or above else []

    def check_string(self, instance, schema, path):
        byte_length = len(instance.encode("utf-8"))
        limits = (
            ("minLength", len(instance) < schema.get("minLength", 0)),
            ("maxLength", len(instance) > schema.get("maxLength", len(instance))),
            ("minimumUtf8ByteLength", byte_length < schema.get("minimumUtf8ByteLength", 0)),
            ("maximumUtf8ByteLength", byte_length > schema.get("maximumUtf8ByteLength", byte_length)),
        )
        problems = [f"{path}: {keyword} violated" for keyword, violated in limits if violated]
        if "pattern" in schema and not re.search(anchored_pattern(schema["pattern"]), instance):
            problems.append(f"{path}: pattern {schema['pattern']} not matched")
        return problems

    def check_object(self, instance, schema, document_name, path):
        properties = schema.get("properties", {})
        problems = [f"{path}: missing {name}" for name in schema.get("required", []) if name not in instance]
        for name, value in instance.items():
            if name in properties:
                problems += self.check(value, properties[name], document_name, f"{path}.{name}")
            elif schema.get("additionalProperties") is False:
                problems.append(f"{path}: unknown member {name}")
        return problems

    def check_array(self, instance, schema, document_name, path):
        problems = []
        if len(instance) < schema.get("minItems", 0) or len(instance) > schema.get("maxItems", len(instance)):
            problems.append(f"{path}: item count {len(instance)} is outside the limits")
        if schema.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in instance}) != len(instance):
            problems.append(f"{path}: items are not unique")
        prefix_schemas = schema.get("prefixItems", [])
        for position, item in enumerate(instance):
            item_schema = prefix_schemas[position] if position < len(prefix_schemas) else schema.get("items")
            if item_schema is not None:
                problems += self.check(item, item_schema, document_name, f"{path}[{position}]")
        return problems

    def check_combinators(self, instance, schema, document_name, path):
        problems = []
        for sub_schema in schema.get("allOf", []):
            problems += self.check(instance, sub_schema, document_name, path)
        if "anyOf" in schema and all(self.check(instance, option, document_name, path) for option in schema["anyOf"]):
            problems.append(f"{path}: no alternative of anyOf holds")
        if "not" in schema and not self.check(instance, schema["not"], document_name, path):
            problems.append(f"{path}: matches a forbidden schema")
        if "if" in schema:
            condition_holds = not self.check(instance, schema["if"], document_name, path)
            branch = schema.get("then") if condition_holds else schema.get("else")
            if branch is not None:
                problems += self.check(instance, branch, document_name, path)
        return problems
