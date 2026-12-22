import json


class Raw:
    def __init__(self, text):
        self.text = text


def compact_text(value):
    if isinstance(value, Raw):
        return value.text
    if isinstance(value, dict):
        return "{" + ",".join(f"{json.dumps(name, ensure_ascii=False)}:{compact_text(member)}" for name, member in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(compact_text(element) for element in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def padded_to_bytes(message, total_bytes):
    shortfall = total_bytes - len(compact_text({**message, "padding": ""}).encode("utf-8"))
    if shortfall < 0:
        raise ValueError(f"message is already longer than {total_bytes} bytes")
    return {**message, "padding": "x" * shortfall}
