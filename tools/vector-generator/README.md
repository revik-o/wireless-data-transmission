# Vector generator

Python 3, standard library only. `python3 tools/vector-generator/generate_vectors.py` writes the conformance vectors to `docs/protocol/vectors/`; `--check` fails when a file is missing, stale or no longer generated. Tests: `cd tools/vector-generator && python3 -B -m unittest discover -s tests -t .`.

## Reference primitives and official vectors

The generator needs no dependency and does not call the Kotlin or Rust code. `blake3_reference.py` (hash mode with extended output), `x25519_reference.py`, `chacha20_poly1305_reference.py` and `noise_handshake_reference.py` with `noise_symmetric_reference.py` (`Noise_XX_25519_ChaChaPoly_SHA256`, Noise revision 34) are plain Python written from the specifications; SHA-256, HMAC and HKDF use `hashlib` and `hmac`. `official_vector_checks.py` runs each of them against the official vectors in `official_vectors/`: `generate_vectors.py` runs it before it builds any document, with `--check` as well, and stops with `OfficialVectorMismatch` when a value differs, and `tests/test_official_primitive_vectors.py` runs it as unit tests:

| Primitive | Official vectors | Source and checksum | License |
|---|---|---|---|
| BLAKE3 | all 35 cases of `test_vectors.json`, the 131-byte extended output and the 32-byte hash, 0 to 102,400 bytes (`blake3_test_vectors.json`, verbatim) | https://raw.githubusercontent.com/BLAKE3-team/BLAKE3/master/test_vectors/test_vectors.json, SHA-256 `dcb91ea8accc77e6d6e632af7cdc1a99a9f3ae78cf648da595c7d064db32f624` | CC0 1.0 or Apache-2.0 |
| X25519 | RFC 7748 section 5.2 (two vectors, 1 and 1,000 iterations) and section 6.1 | https://www.rfc-editor.org/rfc/rfc7748.txt, SHA-256 `279ca0ecc5e92e2962e27b846986aeb74729d9dd34bd4a04a362f80dcb596ad3` | IETF Trust, test vectors of an RFC |
| ChaCha20-Poly1305 | RFC 8439 section 2.5.2 (Poly1305), 2.8.2 and appendix A.5 (AEAD) | https://www.rfc-editor.org/rfc/rfc8439.txt, SHA-256 `25bef70fbf7a07ff45c2fe4cb7c6ce954eac687413d8610603268b4e4415324c` | IETF Trust, test vectors of an RFC |
| Noise XX | The `Noise_XX_25519_ChaChaPoly_SHA256` vector of noise-c and the one of cacophony: three handshake messages, the handshake hash and three transport messages each (`noise_xx_25519_chachapoly_sha256_vectors.json`, from which the generator writes `docs/protocol/vectors/noise/official-noise-vectors.json` with the license notices) | https://raw.githubusercontent.com/rweather/noise-c/master/tests/vector/noise-c-basic.txt, SHA-256 `e826749cf90efda26be85410381f4b1f75552c61c7c0dcad7f9ffb4d639e4e45`; https://raw.githubusercontent.com/centromere/cacophony/master/vectors/cacophony.txt, SHA-256 `3bde7c09a6f349ee11c825c50fcc02649f8f02a47c857a459206b357f9386cae` | MIT (noise-c), Unlicense (cacophony) |
| HKDF-SHA256 | RFC 5869 test cases 1 to 3, written into `sas/hkdf-rfc5869.json` | RFC 5869 appendix A | IETF Trust |

`official_vectors/noise_xx_25519_chachapoly_sha256_vectors.json` holds the entries named `Noise_XX_25519_ChaChaPoly_SHA256` of the two source files, unchanged, selected once by name; `rfc_7748_and_8439_vectors.json` holds the values of the RFC sections above as lowercase hex. BLAKE3 keyed hash and key derivation are not implemented, because the protocol uses the default hash mode only. The reference also reproduces every case of the architect's hostile public key file of 2026-12-14 byte for byte, which is a second check of X25519 and of the Noise code, and the unchecked X25519 gives the all-zero result for every low-order input, as the file's provenance states.

## Transition tables

`transition_tables.json` holds the PROTOCOL.md 7.14 sender and receiver tables as data: the verbatim source lines, the rows transcribed from them, the procedures they name, and the `(state, input)` pairs that the default rule ignores (`ignoredPairs`, with the reason `ignoredByDefault` or `ambiguous`). `transition_completeness.py` fails on a pair with no row, an undefined state, input, action, timer, trace event, message type or journal record, a terminal state that can be left, and a source line that differs from PROTOCOL.md. `generate_vectors.py` runs it on every run and `--check`. `transition_walker.py` walks a sequence of steps through the tables; the `reliability_*_cases.py` files hold the sequences, and every generated sequence must walk. When PROTOCOL.md 7.14 changes, edit the JSON in the same change.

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
