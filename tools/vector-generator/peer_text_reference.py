import re

SINGLE_LINE = "singleLine"
SEVERAL_LINES = "severalLines"
REPLACEMENT_CHARACTER = "\ufffd"
LINE_BREAK = "\n"
KEPT_IN_SEVERAL_LINES = ("\n", "\t")
LINE_BREAK_PATTERN = re.compile("\r\n|\r|\n|\u2028|\u2029")
REPLACED_RANGES = ((0x0000, 0x001F), (0x007F, 0x009F), (0x2028, 0x202E), (0x2066, 0x2069))
REMOVED_RANGES = ((0x061C, 0x061C), (0x17B4, 0x17B5), (0x200B, 0x200B), (0x200E, 0x200F), (0x2060, 0x2065), (0x206A, 0x206F), (0xFEFF, 0xFEFF), (0xFFF0, 0xFFFB))
NOTHING_TO_SEE_RANGES = (
    (0x0020, 0x0020),
    (0x00A0, 0x00A0),
    (0x00AD, 0x00AD),
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x1680, 0x1680),
    (0x180B, 0x180F),
    (0x2000, 0x200A),
    (0x200C, 0x200D),
    (0x202F, 0x202F),
    (0x205F, 0x205F),
    (0x2800, 0x2800),
    (0x3000, 0x3000),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFFA0, 0xFFA0),
    (0x13430, 0x1343F),
    (0x13441, 0x13442),
    (0x16FE4, 0x16FE4),
    (0x1BCA0, 0x1BCA3),
    (0x1D159, 0x1D159),
    (0x1D173, 0x1D17A),
    (0xE0000, 0xE0FFF),
)


def is_inside(character, ranges):
    return any(first <= ord(character) <= last for first, last in ranges)


def cleaned_character(character, kept):
    if character in kept:
        return character
    if is_inside(character, REPLACED_RANGES):
        return REPLACEMENT_CHARACTER
    return "" if is_inside(character, REMOVED_RANGES) else character


def clean_text(text, kind):
    if kind == SEVERAL_LINES:
        text = LINE_BREAK_PATTERN.sub(LINE_BREAK, text)
    kept = KEPT_IN_SEVERAL_LINES if kind == SEVERAL_LINES else ()
    return "".join(cleaned_character(character, kept) for character in text)


def has_nothing_to_see(cleaned):
    return all(is_inside(character, NOTHING_TO_SEE_RANGES) for character in cleaned)
