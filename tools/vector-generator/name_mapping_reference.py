import json
from pathlib import Path

from name_length_rule import NameParts, counted_parts, name_parts

POSIX = "posix"
WINDOWS_COMPATIBLE = "windowsCompatible"
FORMAT_CHARACTERS = {0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x206A)}
POSIX_REPLACED = {*(chr(code) for code in range(1, 32)), chr(0x7F), *(chr(code) for code in FORMAT_CHARACTERS)}
WINDOWS_FORBIDDEN = set('<>:"\\|?*')
RESERVED_STEMS = {
    "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$",
    *(f"COM{digit}" for digit in "123456789\u00b9\u00b2\u00b3"),
    *(f"LPT{digit}" for digit in "123456789\u00b9\u00b2\u00b3"),
}


FOLDING_TABLE = {
    chr(int(source, 16)): chr(int(target, 16))
    for source, target in json.loads((Path(__file__).resolve().parent / "unicode_16_0_0_simple_case_folding.json").read_text())["mappings"].items()
}
ASCII_LOWERCASE_TO_UPPERCASE = {chr(code): chr(code - 32) for code in range(ord("a"), ord("z") + 1)}


def ascii_uppercase(text):
    return "".join(ASCII_LOWERCASE_TO_UPPERCASE.get(character, character) for character in text)


def simple_case_folded(text):
    return "".join(FOLDING_TABLE.get(character, character) for character in text)


def replace_characters(text, replaced):
    return "".join("_" if character in replaced else character for character in text)


def map_component(component, profile):
    text = replace_characters(component, POSIX_REPLACED)
    if profile == POSIX:
        return text
    text = replace_characters(text, WINDOWS_FORBIDDEN)
    stripped = text.rstrip(". ")
    text = stripped + "_" * (len(text) - len(stripped))
    stem = text.split(".", 1)[0].rstrip(" ")
    return stem + "_" + text[len(stem):] if ascii_uppercase(stem) in RESERVED_STEMS else text


def comparison_key(name, profile):
    return name if profile == POSIX else simple_case_folded(name)


def with_counter(name, counter, is_directory, destination_limit=None):
    parts = name if isinstance(name, NameParts) else name_parts(name, name, is_directory, None)
    return counted_parts(parts, counter, destination_limit).text()


def choose_name(parts, taken, links, profile, is_directory, destination_limit=None):
    candidate, counter = parts, 0
    while True:
        key = comparison_key(candidate.text(), profile)
        if key in links:
            return None
        if key not in taken:
            return candidate.text()
        counter += 1
        candidate = counted_parts(parts, counter, destination_limit)


def saved_paths(profile, existing_names, entries, existing_links=(), destination_limit=None):
    taken_by_parent = {"": {comparison_key(name, profile) for name in existing_names}}
    links_by_parent = {"": {comparison_key(name, profile) for name in existing_links}}
    saved_by_original = {}
    results = []
    for _, relative_path, entry_kind in sorted(entries):
        components = relative_path.split("/")
        parent_saved, parent_original, rejected = "", "", False
        for position, component in enumerate(components):
            is_directory = position < len(components) - 1 or entry_kind == "directory"
            original = f"{parent_original}/{component}"
            if not is_directory or original not in saved_by_original:
                taken = taken_by_parent.setdefault(parent_saved, set())
                parts = name_parts(map_component(component, profile), component, is_directory, destination_limit)
                chosen = choose_name(parts, taken, links_by_parent.get(parent_saved, set()), profile, is_directory, destination_limit)
                if chosen is None:
                    rejected = True
                    break
                taken.add(comparison_key(chosen, profile))
                saved_by_original[original] = f"{parent_saved}/{chosen}" if parent_saved else chosen
            parent_saved, parent_original = saved_by_original[original], original
        results.append(None if rejected else parent_saved)
    return results
