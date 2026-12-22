from blake3_reference import blake3
from name_length_rule import HASH_CHARACTERS, UTF16_CODE_UNITS, UTF8_BYTES, measured_length
from name_mapping_reference import POSIX, WINDOWS_COMPATIBLE, map_component, saved_paths
from path_cases import collision_record, exceeds_component_limit
from sender_name_rule import rewritten_text, sender_name
from vector_mismatch import require_same

UTF8_LIMIT = {"unit": UTF8_BYTES, "maximum": 255, "platforms": ["android", "linux"]}
UTF16_LIMIT = {"unit": UTF16_CODE_UNITS, "maximum": 255, "platforms": ["windows"]}
FILE = "file"


def long_component_specifications():
    sixteen_extension = "." + "e" * 15
    seventeen_extension = "." + "e" * 16
    return [
        ("a name of exactly 255 bytes is not shortened", POSIX, UTF8_LIMIT, "a" * 251 + ".txt", False),
        ("a name of 256 bytes keeps its extension and the stem shrinks to 242 characters", POSIX, UTF8_LIMIT, "a" * 252 + ".txt", False),
        ("a name without a dot of 256 bytes", POSIX, UTF8_LIMIT, "b" * 256, False),
        ("a name without a dot of 255 bytes is not shortened", POSIX, UTF8_LIMIT, "b" * 255, False),
        ("a name of 1,000 bytes with an extension", POSIX, UTF8_LIMIT, "c" * 996 + ".txt", False),
        ("an extension of 16 code points, the dot included, is kept", POSIX, UTF8_LIMIT, "d" * 300 + sixteen_extension, False),
        ("an extension of 17 code points counts as all stem", POSIX, UTF8_LIMIT, "d" * 300 + seventeen_extension, False),
        ("the last dot decides, a.tar.gz style", POSIX, UTF8_LIMIT, "f" * 300 + ".tar.gz", False),
        ("a name that starts with a dot has no extension", POSIX, UTF8_LIMIT, "." + "g" * 300, False),
        ("a name that ends with a dot has no extension", POSIX, UTF8_LIMIT, "h" * 300 + ".", False),
        ("a directory has no extension", POSIX, UTF8_LIMIT, "i" * 300 + ".d", True),
        ("two-byte characters are cut at a character boundary", POSIX, UTF8_LIMIT, "\u00e9" * 128, False),
        ("three-byte characters", POSIX, UTF8_LIMIT, "\u20ac" * 86, False),
        ("four-byte characters, 61 fit and 62 do not", POSIX, UTF8_LIMIT, "\U0001f600" * 64, False),
        ("a four-byte extension of 16 code points is kept", POSIX, UTF8_LIMIT, "j" * 300 + "." + "\U0001f600" * 15, False),
        ("a name of 255 bytes of two-byte characters is not shortened", POSIX, UTF8_LIMIT, "\u00e9" * 127 + "a", False),
        ("windowsCompatible with a limit of 255 bytes", WINDOWS_COMPATIBLE, UTF8_LIMIT, "k" * 256, False),
        ("windowsCompatible, 255 UTF-16 code units are not shortened", WINDOWS_COMPATIBLE, UTF16_LIMIT, "l" * 251 + ".txt", False),
        ("windowsCompatible, 256 UTF-16 code units", WINDOWS_COMPATIBLE, UTF16_LIMIT, "l" * 252 + ".txt", False),
        ("windowsCompatible, surrogate pairs count two units each", WINDOWS_COMPATIBLE, UTF16_LIMIT, "\U0001f600" * 128, False),
        ("windowsCompatible, 255 units of surrogate pairs and one unit are not shortened", WINDOWS_COMPATIBLE, UTF16_LIMIT, "\U0001f600" * 127 + "m", False),
        ("windowsCompatible, two-byte characters fit by units, not by bytes", WINDOWS_COMPATIBLE, UTF16_LIMIT, "\u00e9" * 255, False),
        ("windowsCompatible, two-byte characters past 255 units", WINDOWS_COMPATIBLE, UTF16_LIMIT, "\u00e9" * 256, False),
        ("windowsCompatible, a long directory", WINDOWS_COMPATIBLE, UTF16_LIMIT, "n" * 300 + ".d", True),
        ("the tag hashes the name as received: forbidden characters become underscores on Android shared storage", WINDOWS_COMPATIBLE, UTF8_LIMIT, "p" * 200 + ':"<>|?*' + "p" * 100 + ".txt", False),
        ("the tag hashes the name as received: forbidden characters, 255 UTF-16 units on Windows", WINDOWS_COMPATIBLE, UTF16_LIMIT, "q" * 200 + ":" + "q" * 100 + ".txt", False),
        ("the tag hashes the name as received: trailing dots become underscores", WINDOWS_COMPATIBLE, UTF16_LIMIT, "r" * 300 + "...", False),
        ("the tag hashes the name as received: a bidirectional override becomes an underscore on posix", POSIX, UTF8_LIMIT, "s" * 200 + "\u202e" + "s" * 100 + ".exe", False),
        ("the tag hashes the name as received: a reserved name stem with a long extension", WINDOWS_COMPATIBLE, UTF16_LIMIT, "CON." + "t" * 300, False),
        ("the tag hashes the name as received: control characters on posix", POSIX, UTF8_LIMIT, "u" * 150 + "\x01\t" + "u" * 150, False),
        ("a reserved name of 255 bytes grows to 256 bytes by the underscore, Linux and Android", WINDOWS_COMPATIBLE, UTF8_LIMIT, "CON." + "x" * 251, False),
        ("a reserved name of 255 UTF-16 code units grows to 256 units by the underscore, Windows", WINDOWS_COMPATIBLE, UTF16_LIMIT, "CON." + "x" * 251, False),
        ("a reserved name with an extension grows to 256 units, the extension is kept, Windows", WINDOWS_COMPATIBLE, UTF16_LIMIT, "NUL." + "a" * 247 + ".txt", False),
        ("a reserved name in lowercase with two-byte characters grows to 256 bytes, Linux and Android", WINDOWS_COMPATIBLE, UTF8_LIMIT, "con." + "\u00e9" * 125 + "z", False),
    ]


def sender_rewrite_specifications():
    return [
        ("sender: 300 invalid bytes and an extension are shortened and keep the tag", b"\xff" * 300 + b".txt", False),
        ("sender: 100 invalid bytes without an extension are shortened", b"\xff" * 100, False),
        ("sender: ASCII and one invalid byte in a name that becomes 256 bytes", b"a" * 240 + b"\xff.txt", False),
        ("sender: a short name with one invalid byte keeps its length and gets the tag", b"\xff.txt", False),
        ("sender: a truncated three-byte sequence e2 82 followed by A becomes two replacement characters and A", b"\xe2\x82A.txt", False),
        ("sender: a truncated four-byte sequence f0 9f 98 becomes three replacement characters", b"\xf0\x9f\x98.txt", False),
        ("sender: an overlong encoding c0 af becomes two replacement characters", b"\xc0\xaf.txt", False),
        ("sender: a directory with invalid bytes has no extension", b"d" * 100 + b"\xfe" * 100 + b".d", True),
    ]


def sender_rewrite_cases():
    cases = []
    for name, original_bytes, is_directory in sender_rewrite_specifications():
        text = rewritten_text(original_bytes)
        cases.append({
            "name": name,
            "origin": "senderRewrite",
            "profile": POSIX,
            "destinationLimit": UTF8_LIMIT,
            "originalNameBytesHex": original_bytes.hex(),
            "component": text,
            "componentKind": "directory" if is_directory else FILE,
            "mappedByProfile": text,
            "originalBlake3PrefixHex": blake3(original_bytes).hex()[:HASH_CHARACTERS],
            "beyondPathLimit": False,
            "expected": sender_name(original_bytes, is_directory, UTF8_LIMIT),
            "expectedLength": measured_length(sender_name(original_bytes, is_directory, UTF8_LIMIT), UTF8_BYTES),
        })
    return cases


def beyond_path_limit(path):
    return any(exceeds_component_limit(component) for component in path.split("/"))


def long_component_document():
    cases = []
    for name, profile, limit, component, is_directory in long_component_specifications():
        mapped = map_component(component, profile)
        saved = saved_paths(profile, [], [(0, component, "directory" if is_directory else FILE)], [], limit)[0]
        cases.append({
            "name": name,
            "origin": "received",
            "profile": profile,
            "destinationLimit": limit,
            "component": component,
            "componentKind": "directory" if is_directory else FILE,
            "mappedByProfile": mapped,
            "originalBlake3PrefixHex": blake3(component.encode("utf-8")).hex()[:HASH_CHARACTERS],
            "beyondPathLimit": beyond_path_limit(component),
            "expected": saved,
            "expectedLength": measured_length(saved, limit["unit"]),
        })
    return {"vectorSet": "longComponents", "specification": "PROTOCOL.md 7.9, the length rule, and 7.7 item 5 for the sender", "cases": cases + sender_rewrite_cases()}


def numbered(count, path):
    return [(index, path, FILE) for index in range(count)]


def long_collision_specifications():
    maximum_name = "a" * 251 + ".txt"
    long_stem = "x" * 300
    surrogate_name = "\U0001f600" * 125 + ".txt"
    return [
        ("two files of exactly 255 bytes", POSIX, UTF8_LIMIT, [], numbered(2, maximum_name), []),
        ("three files of exactly 255 bytes", POSIX, UTF8_LIMIT, [], numbered(3, maximum_name), []),
        ("eleven files of exactly 255 bytes, the counter grows to two digits", POSIX, UTF8_LIMIT, [], numbered(11, maximum_name), []),
        ("a file of exactly 255 bytes next to an existing file of that name", POSIX, UTF8_LIMIT, [maximum_name], numbered(1, maximum_name), []),
        ("two files of 300 bytes without a dot, both shortened to the same name", POSIX, UTF8_LIMIT, [], numbered(2, long_stem), []),
        ("three files of 300 bytes with an extension", POSIX, UTF8_LIMIT, [], numbered(3, long_stem + ".txt"), []),
        ("two long names with the same first 246 characters get different hashes", POSIX, UTF8_LIMIT, [], [(0, "y" * 300, FILE), (1, "y" * 299 + "z", FILE)], []),
        ("a shortened name next to an existing file of its shortened name", POSIX, UTF8_LIMIT, ["PLACEHOLDER"], numbered(1, long_stem), []),
        ("windowsCompatible names of 255 bytes that differ by case", WINDOWS_COMPATIBLE, UTF8_LIMIT, [], [(0, "A" * 251 + ".txt", FILE), (1, "a" * 251 + ".TXT", FILE)], []),
        ("windowsCompatible long names that differ by case, shortened", WINDOWS_COMPATIBLE, UTF8_LIMIT, [], [(0, "B" * 300, FILE), (1, "b" * 300, FILE)], []),
        ("windowsCompatible surrogate pairs, the stem loses two characters for the counter", WINDOWS_COMPATIBLE, UTF16_LIMIT, [], numbered(2, surrogate_name), []),
        ("windowsCompatible directories of 255 units that differ by case, with an entry below", WINDOWS_COMPATIBLE, UTF16_LIMIT, [], [(0, "D" * 255, "directory"), (1, "D" * 255 + "/f.txt", FILE), (2, "d" * 255, "directory"), (3, "d" * 255 + "/f.txt", FILE)], []),
        ("a link at the first suffixed name of a file of 255 bytes", POSIX, UTF8_LIMIT, [maximum_name], numbered(1, maximum_name), ["a" * 247 + " (1).txt"]),
        ("a folded long extension leaves no extension, the counter follows the tag", POSIX, UTF8_LIMIT, [], numbered(3, "d" * 300 + "." + "e" * 16), []),
        ("a kept extension of 16 code points, the counter goes between the tag and the extension", POSIX, UTF8_LIMIT, [], numbered(2, "d" * 300 + "." + "e" * 15), []),
        ("a name of 255 bytes whose extension is too long to count has no extension, the counter shortens the stem", POSIX, UTF8_LIMIT, [], numbered(2, "a." + "x" * 253), []),
        ("names that differ before the profile rules get different tags and do not collide", WINDOWS_COMPATIBLE, UTF16_LIMIT, [], [(0, "w" * 200 + ":" + "w" * 100, FILE), (1, "w" * 200 + "_" + "w" * 100, FILE)], []),
        ("a link at the shortened name of a long file", POSIX, UTF8_LIMIT, [], numbered(1, long_stem), ["SHORTENED"]),
        ("two reserved names of 255 bytes grow to 256 bytes, Linux and Android, the counter shortens the stem", WINDOWS_COMPATIBLE, UTF8_LIMIT, [], numbered(2, "CON." + "x" * 251), []),
        ("two reserved names of 255 UTF-16 code units grow to 256 units, Windows, the counter shortens the stem", WINDOWS_COMPATIBLE, UTF16_LIMIT, [], numbered(2, "CON." + "x" * 251), []),
        ("a reserved name of 255 bytes with an extension next to an existing file of its shortened name", WINDOWS_COMPATIBLE, UTF16_LIMIT, ["PLACEHOLDER"], numbered(1, "NUL." + "a" * 247 + ".txt"), []),
    ]


def long_collision_document():
    cases = []
    for name, profile, limit, existing_names, entries, existing_links in long_collision_specifications():
        shortened = saved_paths(profile, [], [(0, entries[0][1], FILE)], [], limit)[0]
        resolved_names = [shortened if value == "PLACEHOLDER" else value for value in existing_names]
        resolved_links = [shortened if value == "SHORTENED" else value for value in existing_links]
        expected = saved_paths(profile, resolved_names, entries, resolved_links, limit)
        record = collision_record(name, profile, resolved_names, entries, resolved_links, expected, limit)
        cases.append({**record, "beyondPathLimit": any(beyond_path_limit(path) for _, path, _ in entries)})
    return {"vectorSet": "longNameCollisions", "specification": "PROTOCOL.md 7.9, the length rule and the collision rule", "cases": cases}


def long_component_documents():
    return {"paths/long-components.json": long_component_document(), "paths/long-collisions.json": long_collision_document()}
