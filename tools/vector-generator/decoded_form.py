from protocol_constants import KNOWN_CAPABILITIES


def known_capabilities(capabilities):
    kept = []
    for capability in capabilities:
        if capability in KNOWN_CAPABILITIES and capability not in kept:
            kept.append(capability)
    return kept


def decoded_form(library, instance, schema, document_name):
    if "$ref" in schema:
        target, target_name = library.resolve(schema["$ref"], document_name)
        if schema["$ref"].endswith("/capabilities"):
            return known_capabilities(instance)
        return decoded_form(library, instance, target, target_name)
    if isinstance(instance, dict) and "properties" in schema:
        properties = schema["properties"]
        return {name: decoded_form(library, value, properties[name], document_name) for name, value in instance.items() if name in properties}
    if isinstance(instance, list) and "items" in schema:
        return [decoded_form(library, item, schema["items"], document_name) for item in instance]
    return instance
