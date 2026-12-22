import hashlib

from sas_reference import SAS_INFO, SAS_LENGTH, SAS_SALT, hkdf_sha256, sas_code

RFC_CASES = (
    ("RFC 5869 test case 1, basic", bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42,
     "077709362c2e32df0ddc3f0dc47bba6390b6c73bb50f9c3122ec844ad7c2b3e5",
     "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"),
    ("RFC 5869 test case 2, longer inputs and outputs", bytes(range(0x00, 0x50)), bytes(range(0x60, 0xB0)), bytes(range(0xB0, 0x100)), 82,
     "06a6b88c5853361a06104c9ceb35b45cef760014904671014a193f40c15fc244",
     "b11e398dc80327a1c8e7f78c596a49344f012eda2d4efad8a050cc4c19afa97c59045a99cac7827271cb41c65e590e09da3275600c2f09b8367793a9aca3db71cc30c58179ec3e87c14c01d5c1f3434f1d87"),
    ("RFC 5869 test case 3, zero-length salt and info", bytes([0x0B] * 22), b"", b"", 42,
     "19ef24a32c717b167f33a91d6f648bdf96596776afdb6377ac434c1c293ccb04",
     "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8"),
)


def hkdf_document():
    cases = []
    for name, input_key_material, salt, info, length, expected_key, expected_output in RFC_CASES:
        pseudorandom_key, output = hkdf_sha256(input_key_material, salt, info, length)
        if pseudorandom_key.hex() != expected_key or output.hex() != expected_output:
            raise ValueError(f"{name} does not reproduce the published RFC 5869 values")
        cases.append({
            "name": name,
            "inputKeyMaterialHex": input_key_material.hex(),
            "saltHex": salt.hex(),
            "infoHex": info.hex(),
            "length": length,
            "pseudorandomKeyHex": expected_key,
            "outputKeyMaterialHex": expected_output,
        })
    return {"vectorSet": "hkdfSha256Rfc5869", "hash": "SHA-256", "source": "RFC 5869 appendix A.1 to A.3", "cases": cases}


def find_hash(label, accepts):
    for counter in range(10000000):
        candidate = hashlib.sha256(f"WDT SAS vector {label} {counter}".encode()).digest()
        if accepts(*sas_code(candidate)):
            return candidate
    raise ValueError(f"no handshake hash found for {label}")


def handshake_hashes():
    return [
        ("all zero bytes", bytes(32)),
        ("bytes 00 to 1f", bytes(range(32))),
        ("all ff bytes", bytes([0xFF] * 32)),
        ("a code below 10, five leading zeros", find_hash("below ten", lambda sas_bytes, number: number < 10)),
        ("a code below 1,000, three leading zeros", find_hash("below thousand", lambda sas_bytes, number: 10 <= number < 1000)),
        ("a code below 100,000, one leading zero", find_hash("below hundred thousand", lambda sas_bytes, number: 10000 <= number < 100000)),
        ("first four bytes above 2^31, an unsigned reading", find_hash("unsigned", lambda sas_bytes, number: sas_bytes[0] >= 0x80 and number >= 100000)),
        ("a code above 999,000", find_hash("high", lambda sas_bytes, number: number > 999000)),
    ]


def sas_document():
    cases = []
    for name, handshake_hash in handshake_hashes():
        sas_bytes, sas_number = sas_code(handshake_hash)
        code = f"{sas_number:06d}"
        cases.append({
            "name": name,
            "handshakeHashHex": handshake_hash.hex(),
            "sasBytesHex": sas_bytes.hex(),
            "sasNumber": sas_number,
            "code": code,
            "displayWithSpace": f"{code[:3]} {code[3:]}",
            "displayWithHyphen": f"{code[:3]}-{code[3:]}",
        })
    return {
        "vectorSet": "sasCodes",
        "derivation": {"hash": "SHA-256", "saltHex": SAS_SALT.hex(), "info": SAS_INFO.decode(), "length": SAS_LENGTH, "reading": "first 4 bytes, unsigned 32-bit big-endian, modulo 1,000,000, six digits with leading zeros"},
        "cases": cases,
    }
