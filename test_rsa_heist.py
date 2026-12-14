"""
test_rsa_heist.py — Comprehensive Automated Test Suite
========================================================
Covers:
  1. Key math properties (n, phi, d, CRT parameters).
  2. Standard & CRT decryption equivalence + multi-block binary encryption.
  3. OAEP randomness & tampered ciphertext rejection.
  4. Digital signature verification & tampering checks.
  5. Pure-Python ChaCha20-HMAC Hybrid Encryption & .vault forensic bundle.
  6. .vault metadata tampering & ciphertext tampering detection.
  7. Challenge 1 (Common Modulus), 2A (Small Exponent), 2B (Hastad Broadcast), 3 (Wiener).
  8. RSA Key Security Auditor (strong vs. Wiener-weak vs. Fermat-weak keys).
"""

import copy
import math
import os
import unittest

from rsa_attacks import (
    common_modulus_attack,
    hastad_broadcast_attack_with_trace,
    setup_common_modulus_example,
    setup_hastad_broadcast_example,
    setup_small_exponent_example,
    setup_wiener_example,
    small_exponent_attack,
    fermat_factorization_attack_with_trace,
    setup_fermat_example,
    wiener_attack_with_trace,
)
from rsa_vault import (
    audit_rsa_key,
    benchmark_decryption,
    benchmark_hybrid_vs_chunked,
    chacha20_xor,
    create_vault_bundle,
    decrypt_data,
    encrypt_data,
    generate_prime,
    generate_rsa_keypair,
    open_vault_bundle,
    sign_message,
    verify_signature,
)


class TestDigitalEvidenceVault(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.journalist = generate_rsa_keypair(key_size=1024)
        cls.investigator = generate_rsa_keypair(key_size=1024)

    def test_01_keypair_math_properties(self):
        kp = self.investigator
        phi_n = (kp.private.p - 1) * (kp.private.q - 1)
        self.assertEqual(kp.public.n, kp.private.p * kp.private.q)
        self.assertEqual((kp.public.e * kp.private.d) % phi_n, 1)
        self.assertEqual((kp.private.q * kp.private.q_inv) % kp.private.p, 1)

    def test_02_valid_encrypt_decrypt_standard_and_crt(self):
        evidence = b"Evidence #42: Suspicious transfer of $50,000 from account 9981."
        ciphertext = encrypt_data(evidence, self.investigator.public)
        self.assertEqual(decrypt_data(ciphertext, self.investigator.private, use_crt=False), evidence)
        self.assertEqual(decrypt_data(ciphertext, self.investigator.private, use_crt=True), evidence)

    def test_03_multiblock_binary_and_crt_benchmark(self):
        binary_evidence = os.urandom(500)
        ciphertext = encrypt_data(binary_evidence, self.investigator.public)
        self.assertEqual(decrypt_data(ciphertext, self.investigator.private, use_crt=True), binary_evidence)
        bench = benchmark_decryption(ciphertext, self.investigator.private, iterations=3)
        self.assertGreater(bench["speedup"], 1.0)

    def test_04_oaep_randomness_and_tampered_ciphertext(self):
        msg = b"Identical evidence message"
        c1 = encrypt_data(msg, self.investigator.public)
        c2 = encrypt_data(msg, self.investigator.public)
        self.assertNotEqual(c1, c2)

        tampered = bytearray(c1)
        tampered[len(tampered) // 2] ^= 0x01
        with self.assertRaises(ValueError):
            decrypt_data(bytes(tampered), self.investigator.private, use_crt=True)

    def test_05_digital_signature_valid_and_tamper_checks(self):
        evidence = b"Signed cybercrime forensic report"
        signature = sign_message(evidence, self.journalist.private)
        self.assertTrue(verify_signature(evidence, signature, self.journalist.public))
        self.assertFalse(verify_signature(evidence + b"!", signature, self.journalist.public))
        self.assertFalse(verify_signature(evidence, signature, self.investigator.public))

    def test_06_chacha20_roundtrip(self):
        key = os.urandom(32)
        nonce = os.urandom(12)
        pt = b"Pure Python ChaCha20 RFC 8439 stream cipher verification payload!" * 5
        ct = chacha20_xor(key, nonce, pt)
        self.assertNotEqual(ct, pt)
        self.assertEqual(chacha20_xor(key, nonce, ct), pt)

    def test_07_vault_bundle_hybrid_and_tampering(self):
        evidence = os.urandom(4096)
        bundle = create_vault_bundle(
            evidence, "forensic_dump.bin",
            self.investigator.public, self.journalist.private, self.journalist.public,
            mode="hybrid",
        )
        opened = open_vault_bundle(bundle, self.investigator.private, self.journalist.public, use_crt=True)
        self.assertEqual(opened["plaintext"], evidence)
        self.assertTrue(opened["signature_valid"])
        self.assertTrue(opened["hash_verified"])

        # Tampering with metadata (even just renaming the file!) MUST fail signature check
        tampered_meta = copy.deepcopy(bundle)
        tampered_meta["metadata"]["filename"] = "innocent.txt"
        with self.assertRaises(ValueError):
            open_vault_bundle(tampered_meta, self.investigator.private, self.journalist.public)

    def test_08_hybrid_vs_chunked_benchmark(self):
        res = benchmark_hybrid_vs_chunked(data_size=4096, key_size=1024)
        self.assertGreater(res["total_speedup"], 1.0)


class TestRSAAttacksAndAuditor(unittest.TestCase):
    def test_09_common_modulus_attack(self):
        data = setup_common_modulus_example(b"CommonModulusSecret", key_bits=512)
        rec = common_modulus_attack(data["n"], data["e1"], data["e2"], data["c1"], data["c2"])
        self.assertEqual(rec, data["original_message"])

    def test_10_small_public_exponent_attack(self):
        data = setup_small_exponent_example(b"ShortMsg", key_bits=1024, e=3)
        self.assertEqual(small_exponent_attack(data["c"], data["e"]), data["original_message"])

    def test_11_hastad_broadcast_attack(self):
        data = setup_hastad_broadcast_example(key_bits=512, e=3)
        self.assertTrue(data["m_cubed_exceeds_n1"])  # Proves single cube root would fail!
        rec, trace = hastad_broadcast_attack_with_trace(data["moduli"], data["ciphertexts"], data["e"])
        self.assertEqual(rec, data["original_message"])
        self.assertTrue(trace["exact_cube_root_found"])

    def test_12_wiener_attack_with_trace(self):
        data = setup_wiener_example(key_bits=512)
        res, trace = wiener_attack_with_trace(data["e"], data["n"])
        self.assertIsNotNone(res)
        self.assertEqual(res[0], data["true_d"])
        self.assertGreater(len(trace["convergents_tested"]), 0)

    def test_13_key_security_auditor(self):
        # Wiener-weak key must be flagged CRITICAL
        w = setup_wiener_example(key_bits=512)
        audit_w = audit_rsa_key(w["e"], w["n"], d=w["true_d"], p=w["true_p"], q=w["true_q"])
        self.assertEqual(audit_w["overall_status"], "CRITICAL")

        # Fermat-close primes must be flagged CRITICAL
        p = generate_prime(256)
        q = p + 2
        while not (q % 2 == 1 and all(q % d != 0 for d in (3, 5, 7, 11, 13))):
            q += 2
        # Use a real close prime pair
        q = p + 2
        from rsa_vault import is_probable_prime
        while not is_probable_prime(q):
            q += 2
        n_fermat = p * q
        audit_f = audit_rsa_key(65537, n_fermat, p=p, q=q)
        self.assertEqual(audit_f["overall_status"], "CRITICAL")



    def test_14_fermat_factorization_attack(self):
        data = setup_fermat_example(key_bits=512, max_offset=4096)
        factors, trace = fermat_factorization_attack_with_trace(data["n"])
        self.assertIsNotNone(factors)
        self.assertEqual(set(factors), {data["true_p"], data["true_q"]})
        self.assertGreaterEqual(trace["steps"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
