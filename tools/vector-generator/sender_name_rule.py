from blake3_reference import blake3
from name_length_rule import HASH_CHARACTERS, NameParts, fitted_prefix, split_extension

REPLACEMENT_CHARACTER = "\ufffd"


def rewritten_text(original_bytes):
    text, position = "", 0
    while position < len(original_bytes):
        for length in (1, 2, 3, 4):
            try:
                text += original_bytes[position:position + length].decode("utf-8")
                position += length
                break
            except UnicodeDecodeError:
                continue
        else:
            text += REPLACEMENT_CHARACTER
            position += 1
    return text


def sender_name(original_bytes, is_directory, destination_limit):
    text = rewritten_text(original_bytes)
    stem, extension = split_extension(text, is_directory)
    tag = "~" + blake3(original_bytes).hex()[:HASH_CHARACTERS]
    return NameParts(fitted_prefix(stem, tag + extension, destination_limit), tag, extension).text()
