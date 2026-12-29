# WP-1.4b2: Kotlin transport cipher with decryption in place

- Owner agent: wdt-android-engineer
- Lane: A
- Path scope: `android/core/crypto/`
- Tags: `security`, `protocol`
- Depends on: WP-1.4b1, WP-1.4d. Blocks WP-1.4c.
- Size: at most 800 changed lines; stop with a report before passing it

All work happens uncommitted in the main checkout on `v2.0.0-AI-agents`. No git writes, `git add --intent-to-add` included.

## Goal

A session can encrypt and decrypt transport records with the keys of a handshake: one cipher for each direction, a nonce that can neither repeat nor run over, and decryption into the array of the frame, which the memory budget of D-89 needs.

## Read first

`docs/style/CODING_STYLE.md`; PROTOCOL.md section 5 (sizes, the last paragraph on the limit before encryption) and 4.2; D-06 rules 3, 7 and 10; D-89 point 4 "Buffer rules for Kotlin"; `docs/plan/reviews/WP-1.4b1.md` "For WP-1.4b2" and the directions at its end. The Rust counterpart is `desktop/crates/wdt-crypto/src/transport_cipher.rs`: the same behaviour, in Kotlin's own shape.

## Scope

1. A sending and a receiving cipher, built from `TransportKeys`. Each owns its key in a wiping holder; no array of a key is kept elsewhere. A pair of keys gives its ciphers once: a second pair of ciphers would repeat nonces, so it is refused.
2. Encrypting: the plaintext is 1 to 65,519 bytes, checked before the nonce is used; an oversized record uses no nonce and leaves the cipher usable. The output array has exactly the size of its record (D-89), and WP-1.4c can write the 2-byte length and the ciphertext without one more full copy: propose the shape and say why.
3. Decrypting in place: a frame of 17 to 65,535 bytes in the caller's array, with offset and length; the plaintext lands in the same array, and the call returns its length. Internally in pieces of at most 8 KiB, so that BouncyCastle needs no second full array: show from the BouncyCastle source of our version, or by measuring the allocation, that this holds. BouncyCastle writes plaintext before it has checked the tag: after a failure the range of the frame is zero, and nothing of it is returned.
4. Nonces: 4 zero bytes, then the unsigned 64-bit counter in little endian; 2^64 - 1 is never used, for either operation. The counter goes up only after a success. The counter of a test is set through an `internal` constructor parameter or a test source, never a setter.
5. After a failed decryption (wrong tag, wrong length, replay, reordering) the cipher is disabled for good and its key is zero. After `close()` every call is refused. Failures are typed, of the same kinds as in Rust, and hold no key, plaintext or counter. Any other exception of BouncyCastle also wipes, disables and leaves typed.
6. Threads: one cipher used from two threads, or closed during an operation, never repeats a nonce, returns no cleartext as ciphertext and leaves no key behind (blocking finding 1 of WP-1.4b1 is the example of what goes wrong).
7. Left from the reviews of WP-1.4b1 and WP-1.4d:
   - `SecretBytes.reading` returns a `ByteArray`, a length is needed now: solve it with scope 1.
   - An all-zero private key is refused with a typed failure (`StaticKeyPair`, `X25519KeyPair`). FU-126.
   - `X25519KeyPair`: a generator that throws is a typed failure.
   - `NoiseSymmetricState`, `NoiseKeyDerivation`, `NoiseXxHandshake`: derived keys and the `KeyParameter` copy are wiped also when a call in between throws (`finally`).
   - `InitiatorHandshake`: a test that fails without `synchronized(exchange)`.
   - `HandshakeFixtures`: wait for `BLOCKED` or `TERMINATED` without a deadline of 5 s, one generous test timeout around it.

The handshake may share code with the new cipher where that makes less code; its behaviour does not change, and all its tests stay as they are.

Not in scope: detekt rules, `shortDisplayForm`, the run on the API 19 emulator (all WP-1.4b3), sockets, queues and frames (WP-1.4c).

## Tests

- `noise/transport-nonces.json`: every case, in both directions of the operation, counted; the refused last counter included. The transport messages of `official-noise-vectors.json` if they have some, and a record in both directions after each handshake of `handshakes.json`.
- Sizes 1, 65,519 and one more on both sides of each limit, for frames also 16 and 17; frames at an offset in a larger array, with the bytes around the range unchanged, after a success and after a failure; every piece border (8,191, 8,192, 8,193 bytes and the tag cut by a border).
- A flipped bit in the first piece, in the last piece and in the tag: refused, the range zero, cipher disabled, key zero.
- Replay, reordering, a frame of the other direction.
- Close during an operation, two threads that encrypt at once: distinct nonces, all decryptable in some order.
- Planted defects for scope 1 to 6, at least 15, in a scratch copy under `/tmp/claude-1001/s/911779962004/scratchpad`; name survivors. If you cannot delete the copy, leave it and name it.

## Acceptance

`cd android && ./gradlew :core:crypto:test :core:protocol:test :core:conformance:test lint detektMain detektTest ktlintCheck animalsnifferMain checkLicenses`; `assembleLegacyRelease assembleModernRelease`; style gate on `android`. Nothing that API 19 lacks.

Report under 30 lines: scope items with their tests, the shape of scope 2 and the proof of scope 3, vector counts, planted defects, size, results, what of the behaviour differs from Rust, what remains unwiped inside BouncyCastle, NEW DEPENDENCIES, CHANGED PATHS, open questions.
