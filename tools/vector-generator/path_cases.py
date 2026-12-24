from name_mapping_reference import POSIX, WINDOWS_COMPATIBLE, map_component, saved_paths
from vector_mismatch import require_same

ACCEPTED = "accepted"
REJECTED = "pathRejected"
MAXIMUM_PATH_BYTES = 4096
MAXIMUM_COMPONENT_BYTES = 255
MAXIMUM_COMPONENTS = 128


def exceeds_component_limit(component):
    return len(component.encode("utf-8")) > MAXIMUM_COMPONENT_BYTES


def check_relative_path(path):
    components = path.split("/")
    path_is_bad = path == "" or path.startswith("/") or "\x00" in path
    path_is_bad = path_is_bad or len(path.encode("utf-8")) > MAXIMUM_PATH_BYTES or len(components) > MAXIMUM_COMPONENTS
    component_is_bad = any(part in ("", ".", "..") or exceeds_component_limit(part) for part in components)
    return REJECTED if path_is_bad or component_is_bad else ACCEPTED


def path_of_bytes(total_bytes):
    parts, remaining = [], total_bytes
    while remaining > 256:
        parts.append("a" * 255)
        remaining -= 256
    if remaining == 256:
        parts.append("a" * 254)
        remaining = 1
    return "/".join(parts + ["a" * remaining])


def path_of_two_byte_characters():
    return "/".join(["\u00e9" * 127 + "a"] * 16 + ["a"])


def rule_cases():
    return [
        ("a file name", "a.txt", ACCEPTED),
        ("nested folders", "dir/sub/file.txt", ACCEPTED),
        ("a hidden file", ".hidden", ACCEPTED),
        ("a name of three dots", "...", ACCEPTED),
        ("dots inside a name", "a..b/..c", ACCEPTED),
        ("a backslash is not a separator", "a\\b", ACCEPTED),
        ("a component of 255 bytes", "a" * 255, ACCEPTED),
        ("a component of 255 bytes with two-byte characters", "\u00e9" * 127 + "a", ACCEPTED),
        ("a component of 256 bytes", "a" * 256, REJECTED),
        ("a component of 256 bytes with two-byte characters", "\u00e9" * 128, REJECTED),
        ("a path of exactly 4,096 bytes", path_of_bytes(4096), ACCEPTED),
        ("a path of 4,097 bytes", path_of_bytes(4097), REJECTED),
        ("a path of 4,097 bytes in 2,065 characters", path_of_two_byte_characters(), REJECTED),
        ("a name with a space at each end", " a ", ACCEPTED),
        ("128 components", "/".join(["a"] * 128), ACCEPTED),
        ("129 components", "/".join(["a"] * 129), REJECTED),
        ("an empty path", "", REJECTED),
        ("a leading slash", "/etc/passwd", REJECTED),
        ("an empty component", "a//b", REJECTED),
        ("a trailing slash", "a/", REJECTED),
        ("a dot component", "a/./b", REJECTED),
        ("a leading dot component", "./a", REJECTED),
        ("a parent component", "a/../b", REJECTED),
        ("only a parent component", "..", REJECTED),
        ("only a dot", ".", REJECTED),
        ("a parent component at the end", "a/b/..", REJECTED),
        ("a NUL character", "a\u0000b", REJECTED),
    ]


def link_cases():
    cases = []
    for kind, platforms in (("symbolicLink", ["linux", "windows"]), ("junction", ["windows"]), ("reparsePoint", ["windows"])):
        cases.append({
            "name": f"a {kind} as the final name",
            "relativePath": "target",
            "existingEntries": [{"relativePath": "target", "kind": kind}],
            "appliesTo": platforms,
            "expected": REJECTED,
        })
        cases.append({
            "name": f"a {kind} as a parent directory created by the manifest",
            "relativePath": "folder/inner/file.txt",
            "existingEntries": [{"relativePath": "folder", "kind": "directory"}, {"relativePath": "folder/inner", "kind": kind}],
            "appliesTo": platforms,
            "expected": REJECTED,
        })
    cases.append({
        "name": "an existing ordinary directory as a parent is no path error",
        "relativePath": "folder/file.txt",
        "existingEntries": [{"relativePath": "folder", "kind": "directory"}],
        "appliesTo": ["linux", "windows"],
        "expected": ACCEPTED,
    })
    return cases


def path_rules_document():
    cases = []
    for name, path, expected in rule_cases():
        require_same(f"path rules: {name}", expected, check_relative_path(path))
        cases.append({"name": name, "relativePath": path, "expected": expected})
    return {"vectorSet": "pathRules", "cases": cases + link_cases()}


def mapping_cases():
    bidirectional = "invoice\u202efdp.exe"
    every_format = "x\u200ey\u200fz\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
    shared = [
        ("a bidirectional override", bidirectional, "invoice_fdp.exe"),
        ("every bidirectional and invisible format character", every_format, "x_y_z" + "_" * 9),
        ("control characters", "a\u0001b\tc\u001fd\u007fe", "a_b_c_d_e"),
        ("an ordinary Unicode name", "r\u00e9sum\u00e9 \u2603.pdf", "r\u00e9sum\u00e9 \u2603.pdf"),
    ]
    posix = [
        ("CON is not reserved", "CON", "CON"),
        ("forbidden characters stay", 'a<b>c:d"e\\f|g?h*i', 'a<b>c:d"e\\f|g?h*i'),
        ("a trailing dot stays", "name.", "name."),
        ("a trailing space stays", "name ", "name "),
    ]
    windows = [
        ("forbidden characters", 'a<b>c:d"e\\f|g?h*i', "a_b_c_d_e_f_g_h_i"),
        ("a trailing dot", "name.", "name_"),
        ("three trailing dots", "name...", "name___"),
        ("a trailing space", "name ", "name_"),
        ("a trailing dot and space", "name. ", "name__"),
        ("CON", "CON", "CON_"),
        ("con in lowercase", "con", "con_"),
        ("CON.txt", "CON.txt", "CON_.txt"),
        ("PRN", "PRN", "PRN_"),
        ("AUX with a double extension", "aux.tar.gz", "aux_.tar.gz"),
        ("NUL", "NUL", "NUL_"),
        ("CONIN$", "CONIN$", "CONIN$_"),
        ("conout$.log", "conout$.log", "conout$_.log"),
        ("COM1", "COM1", "COM1_"),
        ("com9.txt", "com9.txt", "com9_.txt"),
        ("LPT1", "LPT1", "LPT1_"),
        ("COM with superscript one", "COM\u00b9", "COM\u00b9_"),
        ("COM with superscript two", "COM\u00b2", "COM\u00b2_"),
        ("lpt with superscript three and an extension", "lpt\u00b3.txt", "lpt\u00b3_.txt"),
        ("a reserved stem followed by a space", "CON .txt", "CON_ .txt"),
        ("a reserved name with a trailing dot, the trailing rule runs first", "nul.", "nul_"),
        ("a reserved stem with a trailing dot", "CON.", "CON_"),
        ("COM10 is not reserved", "COM10", "COM10"),
        ("COM0 is not reserved", "COM0", "COM0"),
        ("CONSOLE is not reserved", "CONSOLE", "CONSOLE"),
        ("a reserved name inside a longer name", "ICON.txt", "ICON.txt"),
        ("a reserved name with a dotless i is not reserved", "CON\u0131N$", "CON\u0131N$"),
        ("a reserved name with a dotted capital I is not reserved", "CON\u0130N$", "CON\u0130N$"),
        ("conın$ as the specification spells it is not reserved", "con\u0131n$", "con\u0131n$"),
        ("a reserved name in mixed ASCII case", "cOnIn$", "cOnIn$_"),
    ]
    return [(profile, name, component, expected) for profile, group in ((POSIX, shared + posix), (WINDOWS_COMPATIBLE, shared + windows)) for name, component, expected in group]


def name_mapping_document():
    cases = []
    for profile, name, component, expected in mapping_cases():
        require_same(f"name mapping {profile}: {name}", expected, map_component(component, profile))
        cases.append({"name": f"{profile}: {name}", "profile": profile, "component": component, "expected": expected})
    return {"vectorSet": "nameMapping", "cases": cases}


def single(path):
    return [(0, path, "file")]


def collision_cases():
    photos = [(0, "Photos", "directory"), (1, "Photos/a.txt", "file"), (2, "photos", "directory"), (3, "photos/b.txt", "file")]
    return [
        ("posix: the same file name twice", POSIX, [], [(0, "a.txt", "file"), (1, "a.txt", "file")], ["a.txt", "a (1).txt"]),
        ("posix: the same file name three times", POSIX, [], [(0, "a.txt", "file"), (1, "a.txt", "file"), (2, "a.txt", "file")], ["a.txt", "a (1).txt", "a (2).txt"]),
        ("posix: names that differ by case stay apart", POSIX, [], [(0, "Report.txt", "file"), (1, "report.txt", "file")], ["Report.txt", "report.txt"]),
        ("windowsCompatible: names that differ by case collide", WINDOWS_COMPATIBLE, [], [(0, "Report.txt", "file"), (1, "report.TXT", "file")], ["Report.txt", "report (1).TXT"]),
        ("windowsCompatible: names that collide after mapping", WINDOWS_COMPATIBLE, [], [(0, "a:b", "file"), (1, "a_b", "file")], ["a_b", "a_b (1)"]),
        ("windowsCompatible: the sharp s and ss are different names", WINDOWS_COMPATIBLE, [], [(0, "\u00df.txt", "file"), (1, "ss.txt", "file")], ["\u00df.txt", "ss.txt"]),
        ("windowsCompatible: a status C fold, capital and final sigma", WINDOWS_COMPATIBLE, [], [(0, "\u03a3.txt", "file"), (1, "\u03c2.txt", "file"), (2, "\u03c3.txt", "file")], ["\u03a3.txt", "\u03c2 (1).txt", "\u03c3 (2).txt"]),
        ("windowsCompatible: dotless i and capital I do not collide", WINDOWS_COMPATIBLE, [], [(0, "\u0131.txt", "file"), (1, "I.txt", "file")], ["\u0131.txt", "I.txt"]),
        ("windowsCompatible: straße and STRASSE do not collide", WINDOWS_COMPATIBLE, [], [(0, "stra\u00dfe", "file"), (1, "STRASSE", "file")], ["stra\u00dfe", "STRASSE"]),
        ("windowsCompatible: a titlecase digraph and its lowercase collide", WINDOWS_COMPATIBLE, [], [(0, "\u01c5", "file"), (1, "\u01c6", "file")], ["\u01c5", "\u01c6 (1)"]),
        ("windowsCompatible: the Kelvin sign and k collide", WINDOWS_COMPATIBLE, [], [(0, "\u212a", "file"), (1, "k", "file")], ["\u212a", "k (1)"]),
        ("windowsCompatible: a status S fold, capital sharp s and sharp s", WINDOWS_COMPATIBLE, [], [(0, "\u00df", "file"), (1, "\u1e9e", "file")], ["\u00df", "\u1e9e (1)"]),
        ("posix: Unicode case variants stay apart", POSIX, [], [(0, "\u03a3", "file"), (1, "\u03c3", "file")], ["\u03a3", "\u03c3"]),
        ("an existing file is never replaced", POSIX, ["report.txt"], single("report.txt"), ["report (1).txt"]),
        ("an existing file and its first copy", POSIX, ["report.txt", "report (1).txt"], single("report.txt"), ["report (2).txt"]),
        ("windowsCompatible: an existing file that differs by case", WINDOWS_COMPATIBLE, ["REPORT.TXT"], single("report.txt"), ["report (1).txt"]),
        ("a link as the mapped name is rejected", POSIX, [], single("report.txt"), [None], ["report.txt"]),
        ("a link as the first suffixed name is rejected", POSIX, ["report.txt"], single("report.txt"), [None], ["report (1).txt"]),
        ("a link as the second suffixed name is rejected", POSIX, ["report.txt", "report (1).txt"], single("report.txt"), [None], ["report (2).txt"]),
        ("a link that differs by case is rejected on windowsCompatible", WINDOWS_COMPATIBLE, [], single("Report.txt"), [None], ["REPORT.TXT"]),
        ("a link that differs by case is not the name on posix", POSIX, [], single("Report.txt"), ["Report.txt"], ["REPORT.TXT"]),
        ("windowsCompatible: directories that differ by case are not merged", WINDOWS_COMPATIBLE, [], photos, ["Photos", "Photos/a.txt", "photos (1)", "photos (1)/b.txt"]),
        ("posix: directories that differ by case stay apart", POSIX, [], photos, ["Photos", "Photos/a.txt", "photos", "photos/b.txt"]),
        ("windowsCompatible: three directories that differ by case", WINDOWS_COMPATIBLE, [], [(0, "Photos", "directory"), (1, "photos", "directory"), (2, "PHOTOS", "directory")], ["Photos", "photos (1)", "PHOTOS (2)"]),
        ("windowsCompatible: files that share a directory and a renamed directory", WINDOWS_COMPATIBLE, [], [(0, "Photos/a.txt", "file"), (1, "Photos/b.txt", "file"), (2, "photos/a.txt", "file")], ["Photos/a.txt", "Photos/b.txt", "photos (1)/a.txt"]),
        ("posix: the suffix goes before the last extension", POSIX, [], [(0, "a.tar.gz", "file"), (1, "a.tar.gz", "file")], ["a.tar.gz", "a.tar (1).gz"]),
        ("posix: a leading dot is not an extension", POSIX, [], [(0, ".bashrc", "file"), (1, ".bashrc", "file")], [".bashrc", ".bashrc (1)"]),
        ("posix: a trailing dot is not an extension", POSIX, [], [(0, "name.", "file"), (1, "name.", "file")], ["name.", "name. (1)"]),
        ("posix: an extension of 17 code points, the dot included, is no extension", POSIX, [], [(0, "notes.abcdefghijklmnop", "file"), (1, "notes.abcdefghijklmnop", "file")], ["notes.abcdefghijklmnop", "notes.abcdefghijklmnop (1)"]),
        ("posix: an extension of 16 code points, the dot included, is an extension", POSIX, [], [(0, "notes.abcdefghijklmno", "file"), (1, "notes.abcdefghijklmno", "file")], ["notes.abcdefghijklmno", "notes (1).abcdefghijklmno"]),
        ("posix: a received component of 256 bytes is rejected before the mapping, one of 255 bytes is not", POSIX, [], [(0, "a" * 255, "file"), (1, "b" * 256, "file")], ["a" * 255, None]),
        ("windowsCompatible: a component of 128 two-byte characters, 256 bytes, is rejected although it has 128 UTF-16 code units", WINDOWS_COMPATIBLE, [], [(0, "\u00e9" * 128, "file"), (1, "\u00e9" * 127, "file")], [None, "\u00e9" * 127]),
        ("posix: a directory of 256 bytes is rejected and so is the entry below it", POSIX, [], [(0, "d" * 256, "directory"), (1, "d" * 256 + "/f.txt", "file")], [None, None]),
        ("windowsCompatible: a directory has no extension", WINDOWS_COMPATIBLE, [], [(0, "v1.2", "directory"), (1, "V1.2", "directory")], ["v1.2", "V1.2 (1)"]),
        ("windowsCompatible: directories that collide after mapping", WINDOWS_COMPATIBLE, [], [(0, "a?", "directory"), (1, "a_", "directory")], ["a_", "a_ (1)"]),
    ]


def saved_after_path_rules(profile, existing_names, entries, existing_links):
    accepted = [entry for entry in entries if check_relative_path(entry[1]) == ACCEPTED]
    saved = iter(saved_paths(profile, existing_names, accepted, existing_links))
    return [next(saved) if check_relative_path(entry[1]) == ACCEPTED else None for entry in entries]


def collision_record(name, profile, existing_names, entries, existing_links, expected, destination_limit=None):
    manifest = [{"entryIndex": index, "relativePath": path, "entryKind": kind} for index, path, kind in entries]
    return {
        "name": name,
        "profile": profile,
        **({"destinationLimit": destination_limit} if destination_limit else {}),
        "existingNames": existing_names,
        "existingLinks": existing_links,
        "entries": manifest,
        "expectedSavedRelativePaths": expected,
        "expectedErrorCodes": [REJECTED if path is None else None for path in expected],
    }


def collision_document():
    cases = []
    for name, profile, existing_names, entries, expected, *links in collision_cases():
        existing_links = links[0] if links else []
        require_same(f"collisions: {name}", expected, saved_after_path_rules(profile, existing_names, entries, existing_links))
        cases.append(collision_record(name, profile, existing_names, entries, existing_links, expected))
    return {"vectorSet": "nameCollisions", "cases": cases}
