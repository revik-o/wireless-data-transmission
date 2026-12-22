import unittest

from chacha20_poly1305_reference import AuthenticationFailure, open_sealed
from official_vector_checks import (
    OfficialVectorMismatch,
    check_blake3,
    check_chacha20_poly1305,
    check_noise,
    check_x25519,
    hex_values,
    official,
    require_equal,
    verify_official_vectors,
)


class OfficialVectorsTest(unittest.TestCase):
    def test_blake3_reproduces_all_35_official_cases_with_extended_output(self):
        cases = official("blake3_test_vectors.json")["cases"]

        check_blake3()
        self.assertEqual(35, len(cases))
        self.assertEqual(102400, max(case["input_len"] for case in cases))

    def test_x25519_reproduces_rfc_7748_sections_5_2_and_6_1_and_the_iterations(self):
        check_x25519()

    def test_chacha20_poly1305_reproduces_rfc_8439_sections_2_5_2_2_8_2_and_a_5(self):
        check_chacha20_poly1305()

    def test_noise_reproduces_both_official_xx_vectors(self):
        check_noise()
        self.assertEqual("Noise_XX_25519_ChaChaPoly_SHA256", official("noise_xx_25519_chachapoly_sha256_vectors.json")["protocolName"])

    def test_the_whole_verification_that_generation_runs_passes(self):
        verify_official_vectors()

    def test_a_difference_is_reported_as_a_mismatch(self):
        with self.assertRaises(OfficialVectorMismatch):
            require_equal("label", b"a", b"b")

    def test_a_flipped_bit_in_the_ciphertext_the_tag_or_the_associated_data_fails(self):
        vector = hex_values(official("rfc_7748_and_8439_vectors.json")["rfc8439"]["aeadSection282"])
        sealed = vector["ciphertextHex"] + vector["tagHex"]
        for position in (0, len(sealed) - 1):
            with self.subTest(position=position), self.assertRaises(AuthenticationFailure):
                open_sealed(vector["keyHex"], vector["nonceHex"], vector["associatedDataHex"], sealed[:position] + bytes([sealed[position] ^ 1]) + sealed[position + 1:])
        with self.assertRaises(AuthenticationFailure):
            open_sealed(vector["keyHex"], vector["nonceHex"], vector["associatedDataHex"] + b"\x00", sealed)
