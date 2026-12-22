from blake3_reference import blake3

UTF8_BYTES = "utf8Bytes"
UTF16_CODE_UNITS = "utf16CodeUnits"
MAXIMUM_KEPT_EXTENSION_CODE_POINTS = 16
HASH_CHARACTERS = 8


def measured_length(text, unit):
    return len(text.encode("utf-8")) if unit == UTF8_BYTES else len(text.encode("utf-16-le")) // 2


def split_extension(name, is_directory):
    last_dot = name.rfind(".")
    if is_directory or last_dot <= 0 or last_dot == len(name) - 1:
        return name, ""
    extension = name[last_dot:]
    if len(extension) > MAXIMUM_KEPT_EXTENSION_CODE_POINTS:
        return name, ""
    return name[:last_dot], extension


class NameParts:
    def __init__(self, prefix, tag, extension):
        self.prefix = prefix
        self.tag = tag
        self.extension = extension

    def text(self):
        return self.prefix + self.tag + self.extension


def fitted_prefix(prefix, tail, destination_limit):
    unit, maximum = destination_limit["unit"], destination_limit["maximum"]
    while prefix and measured_length(prefix + tail, unit) > maximum:
        prefix = prefix[:-1]
    return prefix


def name_parts(mapped, original, is_directory, destination_limit):
    stem, extension = split_extension(mapped, is_directory)
    if destination_limit is None or measured_length(mapped, destination_limit["unit"]) <= destination_limit["maximum"]:
        return NameParts(stem, "", extension)
    tag = "~" + blake3(original.encode("utf-8")).hex()[:HASH_CHARACTERS]
    return NameParts(fitted_prefix(stem, tag + extension, destination_limit), tag, extension)


def counted_parts(parts, counter, destination_limit):
    suffix = f" ({counter})"
    prefix = parts.prefix if destination_limit is None else fitted_prefix(parts.prefix, parts.tag + suffix + parts.extension, destination_limit)
    return NameParts(prefix, parts.tag + suffix, parts.extension)
