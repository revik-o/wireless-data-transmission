# Vector generator

Python 3, standard library only. `python3 tools/vector-generator/generate_vectors.py` writes the conformance vectors to `docs/protocol/vectors/`; `--check` fails when a file is missing, stale or no longer generated. Tests: `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`.

## Unicode simple case folding table

`unicode_16_0_0_simple_case_folding.json` holds the mappings of status C (common) and S (simple) of `CaseFolding.txt` from Unicode 16.0.0, as PROTOCOL.md 7.9 requires for `windowsCompatible` collisions. It is extracted by `extract_case_folding.py` and used by `name_mapping_reference.py` and by the vector files under `paths/`. The generator never calls `str.casefold` or `str.upper` for names.

- Source: https://www.unicode.org/Public/16.0.0/ucd/CaseFolding.txt
- SHA-256 of the source file: `6f1f9c588eb4a5c718d9e8f93b782685e5c7fec872cf05e8e6878053599e09bb`
- Regenerate the table: download the file, check the checksum, then `python3 tools/vector-generator/extract_case_folding.py <CaseFolding.txt> tools/vector-generator/unicode_16_0_0_simple_case_folding.json`.
- License: Unicode License V3 (SPDX `Unicode-3.0`), https://www.unicode.org/license.txt. The notice below applies to the data file and to the table derived from it.

```
UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright (c) 1991-2026 Unicode, Inc.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.
```
