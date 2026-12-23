from peer_text_reference import SEVERAL_LINES, SINGLE_LINE, clean_text, has_nothing_to_see
from vector_mismatch import require_same

NOTHING_TO_SEE_RANGE_ENDS = "\u0020\u00a0\u00ad\u034f\u115f\u1160\u1680\u180b\u180f\u2000\u200a\u200c\u200d\u202f\u205f\u2800\u3000\u3164\ufe00\ufe0f\uffa0\U00013430\U0001343f\U00013441\U00013442\U00016fe4\U0001bca0\U0001bca3\U0001d159\U0001d173\U0001d17a\U000e0000\U000e0fff"
VISIBLE_NEIGHBOURS = "\u0021\u00a1\u00ac\u00ae\u034e\u0350\u115e\u1161\u167f\u1681\u180a\u1810\u1fff\u2010\u2030\u205e\u27ff\u2801\u2fff\u3001\u3163\u3165\ufdff\ufe10\uff9f\uffa1\U0001342f\U00013440\U00013443\U00016fe3\U00016fe5\U0001bc9f\U0001bca4\U0001d158\U0001d15a\U0001d172\U0001d17b\U000dffff\U000e1000"
VISIBLE_FORMAT_CHARACTERS = "\u0600\u0601\u0602\u0603\u0604\u0605\u06dd\u070f\u0890\u0891\u08e2\U000110bd\U000110cd"
RAINBOW_FLAG = "\U0001f3f3\ufe0f\u200d\U0001f308"
TAG_FLAG = "\U0001f3f4\U000e0067\U000e0062\U000e0065\U000e006e\U000e0067\U000e007f"

SINGLE_LINE_CASES = [
    ("U+0000 and U+001F are replaced, U+0020 beside them is kept", "a\u0000b\u001fc\u0020d", "a\ufffdb\ufffdc d", False),
    ("U+007F and U+009F are replaced, U+007E and U+00A0 beside them are kept", "\u007e\u007f\u009f\u00a0", "~\ufffd\ufffd\u00a0", False),
    ("U+2028 and U+202E are replaced, U+2027 and U+202F beside them are kept", "\u2027\u2028\u202e\u202f", "\u2027\ufffd\ufffd\u202f", False),
    ("U+2029 is replaced in one line", "a\u2029b", "a\ufffdb", False),
    ("U+2066 and U+2069 are replaced, U+2065 and U+206A beside them are removed", "a\u2065\u2066\u2069\u206a", "a\ufffd\ufffd", False),
    ("U+061C is removed, U+061B and U+061D are kept", "\u061b\u061c\u061d", "\u061b\u061d", False),
    ("U+200B is removed, U+200A and U+200C are kept", "a\u200a\u200b\u200c", "a\u200a\u200c", False),
    ("U+200E and U+200F are removed, U+200D and U+2010 are kept", "a\u200d\u200e\u200f\u2010", "a\u200d\u2010", False),
    ("U+2060 and U+2065 are removed, U+205F is kept", "a\u205f\u2060\u2065", "a\u205f", False),
    ("U+206A and U+206F are removed, U+2070 is kept", "\u206a\u206f\u2070", "\u2070", False),
    ("U+FEFF is removed, U+FEFE and U+FF00 are kept", "\ufefe\ufeff\uff00", "\ufefe\uff00", False),
    ("U+17B4 and U+17B5 are removed, U+17B3 and U+17B6 are kept", "\u17b3\u17b4\u17b5\u17b6", "\u17b3\u17b6", False),
    ("U+FFF0 and U+FFFB are removed, U+FFEF and U+FFFC are kept", "\uffef\ufff0\ufffb\ufffc", "\uffef\ufffc", False),
    ("CR LF, CR, LF and TAB are each replaced, one for each character", "a\r\nb\rc\nd\te", "a\ufffd\ufffdb\ufffdc\ufffdd\ufffde", False),
    ("a right-to-left override in a file name", "invoice\u202efdp.exe", "invoice\ufffdfdp.exe", False),
    ("an emoji sequence with U+200D and a variation selector is kept", RAINBOW_FLAG, RAINBOW_FLAG, False),
    ("a flag with tag characters is kept", TAG_FLAG, TAG_FLAG, False),
    ("U+200C between letters is kept", "\u0645\u06cc\u200c\u062e", "\u0645\u06cc\u200c\u062e", False),
    ("spaces around a name are kept", "  name  ", "  name  ", False),
    ("an empty text", "", "", True),
    ("spaces only", "   ", "   ", True),
    ("U+3164 only", "\u3164", "\u3164", True),
    ("U+200B only", "\u200b", "", True),
    ("U+180E only", "\u180e", "\u180e", True),
    ("U+E01F0 only", "\U000e01f0", "\U000e01f0", True),
    ("removed characters only", "\u061c\u200e\ufeff", "", True),
    ("a control character only is replaced and therefore visible", "\u0001", "\ufffd", False),
    ("both ends of every range of characters that show nothing", NOTHING_TO_SEE_RANGE_ENDS, NOTHING_TO_SEE_RANGE_ENDS, True),
    *[(f"U+{ord(character):04X} alone is something to see", character, character, False) for character in VISIBLE_NEIGHBOURS],
    *[(f"the visible format character U+{ord(character):04X} alone is something to see", character, character, False) for character in VISIBLE_FORMAT_CHARACTERS],
]

SEVERAL_LINES_CASES = [
    ("CR LF, CR, LF, U+2028 and U+2029 each become one line break", "a\r\nb\rc\nd\u2028e\u2029f", "a\nb\nc\nd\ne\nf"),
    ("LF CR is two line breaks", "a\n\rb", "a\n\nb"),
    ("CR CR LF is two line breaks", "a\r\r\nb", "a\n\nb"),
    ("TAB is kept", "a\tb", "a\tb"),
    ("the other control characters are replaced", "a\u0000\u0008\u000b\u000c\u000e\u001f\u007f\u0085\u009fb", "a\ufffd\ufffd\ufffd\ufffd\ufffd\ufffd\ufffd\ufffd\ufffdb"),
    ("direction controls are replaced and direction marks removed", "a\u202a\u202e\u2066\u2069\u061c\u200e\u200f\ufeffb", "a\ufffd\ufffd\ufffd\ufffdb"),
    ("removed characters do not join CR and LF into one line break", "a\r\u200b\nb", "a\n\nb"),
    ("emoji sequences on two lines are kept", f"{RAINBOW_FLAG}\n{TAG_FLAG}", f"{RAINBOW_FLAG}\n{TAG_FLAG}"),
    ("U+0000 and U+001F are replaced, U+0020 beside them is kept", "\u0000\u001f\u0020", "\ufffd\ufffd "),
    ("U+007F and U+009F are replaced, U+007E and U+00A0 beside them are kept", "\u007e\u007f\u009f\u00a0", "~\ufffd\ufffd\u00a0"),
    ("U+2028 and U+2029 become line breaks, U+202A and U+202E are replaced, U+2027 and U+202F beside them are kept", "\u2027\u2028\u2029\u202a\u202e\u202f", "\u2027\n\n\ufffd\ufffd\u202f"),
    ("U+2066 and U+2069 are replaced, U+2065 and U+206A beside them are removed", "a\u2065\u2066\u2069\u206a", "a\ufffd\ufffd"),
    ("U+061C is removed, U+061B and U+061D are kept", "\u061b\u061c\u061d", "\u061b\u061d"),
    ("U+17B4 and U+17B5 are removed, U+17B3 and U+17B6 are kept", "\u17b3\u17b4\u17b5\u17b6", "\u17b3\u17b6"),
    ("U+200B is removed, U+200A and U+200C are kept", "\u200a\u200b\u200c", "\u200a\u200c"),
    ("U+200E and U+200F are removed, U+200D and U+2010 are kept", "\u200d\u200e\u200f\u2010", "\u200d\u2010"),
    ("U+2060 and U+2065 are removed, U+205F is kept", "\u205f\u2060\u2065", "\u205f"),
    ("U+206A and U+206F are removed, U+2070 is kept", "\u206a\u206f\u2070", "\u2070"),
    ("U+FEFF is removed, U+FEFE and U+FF00 are kept", "\ufefe\ufeff\uff00", "\ufefe\uff00"),
    ("U+FFF0 and U+FFFB are removed, U+FFEF and U+FFFC are kept", "\uffef\ufff0\ufffb\ufffc", "\uffef\ufffc"),
    ("an empty text", "", ""),
]


def single_line_case(name, text, cleaned, nothing_to_see):
    require_same(f"peer text: {name}", cleaned, clean_text(text, SINGLE_LINE))
    require_same(f"peer text: {name}: nothing to see", nothing_to_see, has_nothing_to_see(cleaned))
    return {"name": f"one line: {name}", "kind": SINGLE_LINE, "input": text, "cleaned": cleaned, "nothingToSee": nothing_to_see}


def several_lines_case(name, text, cleaned):
    require_same(f"peer text: {name}", cleaned, clean_text(text, SEVERAL_LINES))
    return {"name": f"several lines: {name}", "kind": SEVERAL_LINES, "input": text, "cleaned": cleaned}


def peer_text_document():
    cases = [single_line_case(*case) for case in SINGLE_LINE_CASES]
    return {"vectorSet": "peerText", "cases": cases + [several_lines_case(*case) for case in SEVERAL_LINES_CASES]}
