"""
rsa_vault.py — Digital Evidence Vault (Core RSA + Hybrid ChaCha20-HMAC + .vault + Key Auditor)
================================================================================================
Implements all cryptographic operations from scratch (Python Standard Library only):
  1. Cryptographically strong prime generation (Miller-Rabin primality test).
  2. RSA key generation (p, q, n, phi(n), e, d via Extended Euclidean Algorithm).
  3. Optimal Asymmetric Encryption Padding (OAEP) with SHA-256 & MGF1.
  4. Pure-Python ChaCha20 stream cipher (RFC 8439) + HMAC-SHA256 (Encrypt-then-MAC).
  5. Hybrid Encryption (RSA-OAEP session key + ChaCha20-HMAC) AND Chunked RSA-OAEP.
  6. BONUS: Fast CRT-based RSA decryption (Garner's formula) + multi-size benchmark.
  7. Digital Signatures (SHA-256 + deterministic padding) & verification.
  8. Forensic .vault Sealed Evidence Bundle with Chain-of-Custody & metadata signing.
  9. RSA Key Security Auditor (checks bit size, Wiener bound, Fermat proximity, small e).
"""

import base64
import hashlib
import hmac
import json
import math
import os
import secrets
import struct
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple


# =============================================================================
# 1. NUMBER THEORY HELPERS
# =============================================================================

def extended_gcd(a: int, b: int) -> Tuple[int, int, int]:
    """
    Iterative Extended Euclidean Algorithm.
    Finds (gcd, x, y) such that: a * x + b * y = gcd(a, b).
    """
    old_r, r = a, b
    old_x, x = 1, 0
    old_y, y = 0, 1

    while r != 0:
        quotient = old_r // r
        old_r, r = r, old_r - quotient * r
        old_x, x = x, old_x - quotient * x
        old_y, y = y, old_y - quotient * y

    return old_r, old_x, old_y


def mod_inverse(a: int, m: int) -> int:
    """Computes x such that (a * x) % m == 1."""
    g, x, _ = extended_gcd(a % m, m)
    if g != 1:
        raise ValueError(f"Modular inverse does not exist (gcd({a}, {m}) = {g}).")
    return x % m


def is_probable_prime(n: int, rounds: int = 40) -> bool:
    """Miller-Rabin Probabilistic Primality Test (40 rounds -> error < 2^-80)."""
    if n < 2:
        return False
    small_primes = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47)
    for p in small_primes:
        if n == p:
            return True
        if n % p == 0:
            return False

    r, d = 0, n - 1
    while d % 2 == 0:
        d //= 2
        r += 1

    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def generate_prime(bits: int) -> int:
    """Generates a random prime integer with exact bit length `bits`."""
    if bits < 16:
        raise ValueError("Prime bit length must be at least 16.")
    while True:
        candidate = secrets.randbits(bits)
        candidate |= (1 << (bits - 1)) | 1
        if is_probable_prime(candidate):
            return candidate


def integer_nth_root(x: int, n: int) -> Tuple[int, bool]:
    """Exact integer n-th root via binary search (zero floating-point loss)."""
    if x < 0:
        raise ValueError("x must be non-negative.")
    if x == 0:
        return 0, True
    low, high = 1, 1 << ((x.bit_length() + n - 1) // n + 1)
    while low <= high:
        mid = (low + high) // 2
        p = mid ** n
        if p == x:
            return mid, True
        elif p < x:
            low = mid + 1
        else:
            high = mid - 1
    return high, False


# =============================================================================
# 2. RSA KEY STRUCTURES & KEY GENERATION
# =============================================================================

@dataclass
class RSAPublicKey:
    e: int
    n: int

    @property
    def byte_length(self) -> int:
        return (self.n.bit_length() + 7) // 8

    @property
    def fingerprint(self) -> str:
        raw = f"{self.e}:{self.n}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:16].upper()


@dataclass
class RSAPrivateKey:
    d: int
    n: int
    p: int
    q: int
    dp: int
    dq: int
    q_inv: int

    @property
    def byte_length(self) -> int:
        return (self.n.bit_length() + 7) // 8


@dataclass
class RSAKeyPair:
    public: RSAPublicKey
    private: RSAPrivateKey


def generate_rsa_keypair(key_size: int = 1024, e: int = 65537) -> RSAKeyPair:
    """Generates an RSA key pair of `key_size` bits with precomputed CRT values."""
    if key_size < 512:
        raise ValueError("Use key_size >= 512 bits to support OAEP padding.")

    half_bits = key_size // 2
    while True:
        p = generate_prime(half_bits)
        q = generate_prime(key_size - half_bits)
        if p == q:
            continue
        if p < q:
            p, q = q, p

        n = p * q
        if n.bit_length() < key_size - 1:
            continue

        phi_n = (p - 1) * (q - 1)
        if math.gcd(e, phi_n) == 1:
            d = mod_inverse(e, phi_n)
            dp = d % (p - 1)
            dq = d % (q - 1)
            q_inv = mod_inverse(q, p)
            return RSAKeyPair(
                public=RSAPublicKey(e=e, n=n),
                private=RSAPrivateKey(d=d, n=n, p=p, q=q, dp=dp, dq=dq, q_inv=q_inv),
            )


# =============================================================================
# 3. OAEP PADDING (RFC 8017) WITH SHA-256 & MGF1
# =============================================================================

def _mgf1(seed: bytes, mask_len: int) -> bytes:
    """Mask Generation Function 1 (MGF1) using SHA-256."""
    h_len = hashlib.sha256().digest_size
    if mask_len > (1 << 32) * h_len:
        raise ValueError("Mask too long.")
    output = bytearray()
    counter = 0
    while len(output) < mask_len:
        output.extend(hashlib.sha256(seed + struct.pack(">I", counter)).digest())
        counter += 1
    return bytes(output[:mask_len])


def _xor_bytes(a: bytes, b: bytes) -> bytes:
    return bytes(x ^ y for x, y in zip(a, b))


def oaep_pad(message: bytes, k: int, label: bytes = b"") -> bytes:
    """Applies RSAES-OAEP padding to `message` for a modulus of `k` bytes."""
    h_len = hashlib.sha256().digest_size
    max_msg_len = k - 2 * h_len - 2
    if len(message) > max_msg_len:
        raise ValueError(f"Message too long for OAEP block ({len(message)} > {max_msg_len}).")

    l_hash = hashlib.sha256(label).digest()
    ps = b"\x00" * (k - len(message) - 2 * h_len - 2)
    db = l_hash + ps + b"\x01" + message

    seed = os.urandom(h_len)
    db_mask = _mgf1(seed, k - h_len - 1)
    masked_db = _xor_bytes(db, db_mask)

    seed_mask = _mgf1(masked_db, h_len)
    masked_seed = _xor_bytes(seed, seed_mask)

    return b"\x00" + masked_seed + masked_db


def oaep_unpad(em: bytes, k: int, label: bytes = b"") -> bytes:
    """Reverses and validates RSAES-OAEP padding; raises ValueError on tampering."""
    h_len = hashlib.sha256().digest_size
    if len(em) != k or k < 2 * h_len + 2:
        raise ValueError("Decryption error: invalid OAEP block length.")

    y = em[0]
    masked_seed = em[1 : 1 + h_len]
    masked_db = em[1 + h_len :]

    seed_mask = _mgf1(masked_db, h_len)
    seed = _xor_bytes(masked_seed, seed_mask)

    db_mask = _mgf1(seed, k - h_len - 1)
    db = _xor_bytes(masked_db, db_mask)

    l_hash = hashlib.sha256(label).digest()
    l_hash_prime = db[:h_len]
    rest = db[h_len:]
    try:
        sep_index = rest.index(b"\x01")
    except ValueError:
        raise ValueError("Decryption error: OAEP separator missing (tampered data).")

    ps = rest[:sep_index]
    if y != 0 or l_hash_prime != l_hash or any(b != 0 for b in ps):
        raise ValueError("Decryption error: OAEP integrity check failed (tampered data).")

    return rest[sep_index + 1 :]


# =============================================================================
# 4. RSA BLOCK & CHUNKED ENCRYPTION / DECRYPTION (STANDARD & CRT)
# =============================================================================

def encrypt_block(block: bytes, pub_key: RSAPublicKey) -> bytes:
    k = pub_key.byte_length
    padded = oaep_pad(block, k)
    c_int = pow(int.from_bytes(padded, "big"), pub_key.e, pub_key.n)
    return c_int.to_bytes(k, "big")


def decrypt_block_standard(cipher_block: bytes, priv_key: RSAPrivateKey) -> bytes:
    k = priv_key.byte_length
    if len(cipher_block) != k:
        raise ValueError("Invalid ciphertext block size.")
    m_int = pow(int.from_bytes(cipher_block, "big"), priv_key.d, priv_key.n)
    return oaep_unpad(m_int.to_bytes(k, "big"), k)


def decrypt_block_crt(cipher_block: bytes, priv_key: RSAPrivateKey) -> bytes:
    """BONUS: Fast RSA decryption using Chinese Remainder Theorem (Garner's formula)."""
    k = priv_key.byte_length
    if len(cipher_block) != k:
        raise ValueError("Invalid ciphertext block size.")
    c_int = int.from_bytes(cipher_block, "big")
    m1 = pow(c_int % priv_key.p, priv_key.dp, priv_key.p)
    m2 = pow(c_int % priv_key.q, priv_key.dq, priv_key.q)
    h = (priv_key.q_inv * (m1 - m2)) % priv_key.p
    m_int = m2 + h * priv_key.q
    return oaep_unpad(m_int.to_bytes(k, "big"), k)


def encrypt_data(plaintext: bytes, pub_key: RSAPublicKey) -> bytes:
    """Chunked RSA-OAEP encryption for arbitrary-length data."""
    k = pub_key.byte_length
    max_chunk = k - 2 * hashlib.sha256().digest_size - 2
    if max_chunk <= 0:
        raise ValueError("Key size too small for OAEP.")
    if len(plaintext) == 0:
        return encrypt_block(b"", pub_key)
    ciphertext = bytearray()
    for i in range(0, len(plaintext), max_chunk):
        ciphertext.extend(encrypt_block(plaintext[i : i + max_chunk], pub_key))
    return bytes(ciphertext)


def decrypt_data(ciphertext: bytes, priv_key: RSAPrivateKey, use_crt: bool = True) -> bytes:
    """Chunked RSA-OAEP decryption (Standard or CRT)."""
    k = priv_key.byte_length
    if len(ciphertext) == 0 or len(ciphertext) % k != 0:
        raise ValueError("Ciphertext length is not a valid multiple of key block size.")
    fn = decrypt_block_crt if use_crt else decrypt_block_standard
    plaintext = bytearray()
    for i in range(0, len(ciphertext), k):
        plaintext.extend(fn(ciphertext[i : i + k], priv_key))
    return bytes(plaintext)


# =============================================================================
# 5. PURE-PYTHON CHACHA20 (RFC 8439) + HMAC-SHA256 FOR HYBRID ENCRYPTION
# =============================================================================

def _rotl32(v: int, c: int) -> int:
    return ((v << c) & 0xFFFFFFFF) | (v >> (32 - c))


def _quarter_round(state: List[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] = _rotl32(state[d] ^ state[a], 16)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotl32(state[b] ^ state[c], 12)
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] = _rotl32(state[d] ^ state[a], 8)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] = _rotl32(state[b] ^ state[c], 7)


def _chacha20_block(key: bytes, counter: int, nonce: bytes) -> bytes:
    """Generates one 64-byte ChaCha20 keystream block (RFC 8439)."""
    constants = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
    key_words = struct.unpack("<8I", key)
    nonce_words = struct.unpack("<3I", nonce)
    initial = list(constants + key_words + (counter & 0xFFFFFFFF,) + nonce_words)
    working = list(initial)

    for _ in range(10):  # 20 rounds (10 column + 10 diagonal)
        _quarter_round(working, 0, 4, 8, 12)
        _quarter_round(working, 1, 5, 9, 13)
        _quarter_round(working, 2, 6, 10, 14)
        _quarter_round(working, 3, 7, 11, 15)
        _quarter_round(working, 0, 5, 10, 15)
        _quarter_round(working, 1, 6, 11, 12)
        _quarter_round(working, 2, 7, 8, 13)
        _quarter_round(working, 3, 4, 9, 14)

    out_words = [(w + i) & 0xFFFFFFFF for w, i in zip(working, initial)]
    return struct.pack("<16I", *out_words)


def chacha20_xor(key: bytes, nonce: bytes, data: bytes, initial_counter: int = 1) -> bytes:
    """Encrypts or decrypts `data` with ChaCha20 (32-byte key, 12-byte nonce)."""
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("ChaCha20 requires 32-byte key and 12-byte nonce.")
    out = bytearray(len(data))
    offset = 0
    counter = initial_counter
    while offset < len(data):
        block = _chacha20_block(key, counter, nonce)
        chunk = data[offset : offset + 64]
        for i, b in enumerate(chunk):
            out[offset + i] = b ^ block[i]
        offset += 64
        counter += 1
    return bytes(out)


# =============================================================================
# 6. DIGITAL SIGNATURES
# =============================================================================

def _emsa_pad_hash(digest: bytes, k: int) -> bytes:
    sha256_prefix = bytes.fromhex("3031300d060960864801650304020105000420")
    t = sha256_prefix + digest
    ps_len = k - len(t) - 3
    if ps_len < 8:
        raise ValueError("Key size too small for signature padding.")
    return b"\x00\x01" + (b"\xff" * ps_len) + b"\x00" + t


def sign_message(message: bytes, sender_priv_key: RSAPrivateKey) -> bytes:
    """Signs `message` using the sender's PRIVATE key (CRT-accelerated)."""
    k = sender_priv_key.byte_length
    em = _emsa_pad_hash(hashlib.sha256(message).digest(), k)
    m_int = int.from_bytes(em, "big")
    s1 = pow(m_int % sender_priv_key.p, sender_priv_key.dp, sender_priv_key.p)
    s2 = pow(m_int % sender_priv_key.q, sender_priv_key.dq, sender_priv_key.q)
    h = (sender_priv_key.q_inv * (s1 - s2)) % sender_priv_key.p
    s_int = s2 + h * sender_priv_key.q
    return s_int.to_bytes(k, "big")


def verify_signature(message: bytes, signature: bytes, sender_pub_key: RSAPublicKey) -> bool:
    """Verifies `signature` against `message` using sender's PUBLIC key."""
    k = sender_pub_key.byte_length
    if len(signature) != k:
        return False
    s_int = int.from_bytes(signature, "big")
    if s_int >= sender_pub_key.n:
        return False
    em_recovered = pow(s_int, sender_pub_key.e, sender_pub_key.n).to_bytes(k, "big")
    em_expected = _emsa_pad_hash(hashlib.sha256(message).digest(), k)
    return secrets.compare_digest(em_recovered, em_expected)


# =============================================================================
# 7. FORENSIC .VAULT SEALED EVIDENCE BUNDLE (HYBRID OR CHUNKED RSA)
# =============================================================================

def _canonical_bundle_payload(metadata: dict, enc_key_b64: str, nonce_b64: str, ct_b64: str) -> bytes:
    """Canonical byte representation signed by the Journalist (protects metadata + ciphertext)."""
    obj = {
        "metadata": metadata,
        "encrypted_session_key_b64": enc_key_b64,
        "nonce_b64": nonce_b64,
        "ciphertext_b64": ct_b64,
    }
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def create_vault_bundle(
    plaintext: bytes,
    filename: str,
    recipient_pub: RSAPublicKey,
    sender_priv: RSAPrivateKey,
    sender_pub: RSAPublicKey,
    mode: str = "hybrid",
) -> dict:
    """
    Packages digital evidence into a tamper-evident .vault JSON bundle.
    - mode='hybrid': ChaCha20-HMAC-SHA256 for payload + RSA-OAEP for 256-bit session key.
    - mode='chunked_rsa': Pure chunked RSA-OAEP for the entire payload.
    Signs BOTH metadata and ciphertext using the Journalist's private key.
    """
    t0 = time.perf_counter()
    timestamp = datetime.now(timezone.utc).isoformat()
    original_sha256 = hashlib.sha256(plaintext).hexdigest()

    metadata = {
        "vault_version": "2.0",
        "encryption_mode": mode,
        "filename": filename or "evidence.txt",
        "original_size_bytes": len(plaintext),
        "original_sha256": original_sha256,
        "created_utc": timestamp,
        "sender_key_fingerprint": sender_pub.fingerprint,
        "recipient_key_fingerprint": recipient_pub.fingerprint,
    }

    if mode == "hybrid":
        # Derive separate encryption & MAC keys from a random 32-byte master session key
        session_secret = os.urandom(32)
        enc_key = hashlib.sha256(session_secret + b"ENC").digest()
        mac_key = hashlib.sha256(session_secret + b"MAC").digest()
        nonce = os.urandom(12)

        ciphertext = chacha20_xor(enc_key, nonce, plaintext)
        enc_session_key = encrypt_block(session_secret, recipient_pub)

        enc_key_b64 = base64.b64encode(enc_session_key).decode("ascii")
        nonce_b64 = base64.b64encode(nonce).decode("ascii")
        ct_b64 = base64.b64encode(ciphertext).decode("ascii")
        hmac_tag = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).hexdigest()
    elif mode == "chunked_rsa":
        ciphertext = encrypt_data(plaintext, recipient_pub)
        enc_key_b64 = ""
        nonce_b64 = ""
        ct_b64 = base64.b64encode(ciphertext).decode("ascii")
        hmac_tag = ""
    else:
        raise ValueError("mode must be 'hybrid' or 'chunked_rsa'.")

    signed_payload = _canonical_bundle_payload(metadata, enc_key_b64, nonce_b64, ct_b64)
    signature = sign_message(signed_payload, sender_priv)
    encrypt_ms = round((time.perf_counter() - t0) * 1000, 3)

    return {
        "metadata": metadata,
        "encrypted_session_key_b64": enc_key_b64,
        "nonce_b64": nonce_b64,
        "ciphertext_b64": ct_b64,
        "hmac_sha256": hmac_tag,
        "journalist_signature_b64": base64.b64encode(signature).decode("ascii"),
        "chain_of_custody": [
            f"[{timestamp}] SEALED & SIGNED by Journalist ({sender_pub.fingerprint}) in {mode} mode ({encrypt_ms} ms)"
        ],
    }


def open_vault_bundle(
    bundle: dict,
    recipient_priv: RSAPrivateKey,
    sender_pub: RSAPublicKey,
    use_crt: bool = True,
) -> dict:
    """
    Verifies and decrypts a .vault bundle:
      1. Verifies Journalist's RSA signature over metadata + ciphertext.
      2. Decrypts session key (or chunked payload) with Standard or CRT RSA-OAEP.
      3. Verifies HMAC-SHA256 (hybrid mode) and decrypts ChaCha20.
      4. Verifies SHA-256 of recovered evidence matches metadata.
    """
    metadata = bundle["metadata"]
    mode = metadata["encryption_mode"]
    enc_key_b64 = bundle.get("encrypted_session_key_b64", "")
    nonce_b64 = bundle.get("nonce_b64", "")
    ct_b64 = bundle["ciphertext_b64"]
    sig_bytes = base64.b64decode(bundle["journalist_signature_b64"])

    # Step 1: Verify Digital Signature FIRST (protects metadata + ciphertext)
    signed_payload = _canonical_bundle_payload(metadata, enc_key_b64, nonce_b64, ct_b64)
    sig_valid = verify_signature(signed_payload, sig_bytes, sender_pub)
    if not sig_valid:
        raise ValueError("SIGNATURE_INVALID: Evidence metadata, ciphertext, or signature was tampered with!")

    # Step 2: Decrypt (time Standard vs CRT)
    t0 = time.perf_counter()
    ciphertext = base64.b64decode(ct_b64)

    if mode == "hybrid":
        enc_session_key = base64.b64decode(enc_key_b64)
        nonce = base64.b64decode(nonce_b64)
        dec_fn = decrypt_block_crt if use_crt else decrypt_block_standard
        session_secret = dec_fn(enc_session_key, recipient_priv)

        enc_key = hashlib.sha256(session_secret + b"ENC").digest()
        mac_key = hashlib.sha256(session_secret + b"MAC").digest()
        expected_hmac = hmac.new(mac_key, nonce + ciphertext, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected_hmac, bundle.get("hmac_sha256", "")):
            raise ValueError("HMAC_INVALID: Ciphertext integrity check failed!")
        plaintext = chacha20_xor(enc_key, nonce, ciphertext)
    elif mode == "chunked_rsa":
        plaintext = decrypt_data(ciphertext, recipient_priv, use_crt=use_crt)
    else:
        raise ValueError(f"Unsupported encryption_mode: {mode}")

    decrypt_ms = round((time.perf_counter() - t0) * 1000, 3)

    # Step 3: Verify SHA-256 matches original evidence
    recovered_sha256 = hashlib.sha256(plaintext).hexdigest()
    if recovered_sha256 != metadata["original_sha256"]:
        raise ValueError("HASH_MISMATCH: Recovered evidence hash does not match metadata!")

    return {
        "plaintext": plaintext,
        "signature_valid": True,
        "hash_verified": True,
        "decrypt_ms": decrypt_ms,
        "mode": mode,
        "filename": metadata["filename"],
    }


# =============================================================================
# 8. BENCHMARKS & RSA KEY SECURITY AUDITOR
# =============================================================================

def benchmark_decryption(ciphertext: bytes, priv_key: RSAPrivateKey, iterations: int = 5) -> dict:
    """Compares Standard RSA decryption speed vs. CRT-based decryption."""
    t0 = time.perf_counter()
    for _ in range(iterations):
        pt_std = decrypt_data(ciphertext, priv_key, use_crt=False)
    std_time = (time.perf_counter() - t0) / iterations

    t1 = time.perf_counter()
    for _ in range(iterations):
        pt_crt = decrypt_data(ciphertext, priv_key, use_crt=True)
    crt_time = (time.perf_counter() - t1) / iterations

    assert pt_std == pt_crt
    speedup = std_time / crt_time if crt_time > 0 else 0.0
    return {
        "standard_ms": round(std_time * 1000, 3),
        "crt_ms": round(crt_time * 1000, 3),
        "speedup": round(speedup, 2),
    }


def benchmark_hybrid_vs_chunked(data_size: int = 16384, key_size: int = 1024) -> dict:
    """Benchmarks Hybrid (RSA-OAEP + ChaCha20-HMAC) vs Pure Chunked RSA-OAEP."""
    kp = generate_rsa_keypair(key_size)
    sample = os.urandom(data_size)

    t0 = time.perf_counter()
    b_hybrid = create_vault_bundle(sample, "bench.bin", kp.public, kp.private, kp.public, mode="hybrid")
    hybrid_enc_ms = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    open_vault_bundle(b_hybrid, kp.private, kp.public, use_crt=True)
    hybrid_dec_ms = (time.perf_counter() - t1) * 1000

    t2 = time.perf_counter()
    b_chunked = create_vault_bundle(sample, "bench.bin", kp.public, kp.private, kp.public, mode="chunked_rsa")
    chunked_enc_ms = (time.perf_counter() - t2) * 1000

    t3 = time.perf_counter()
    open_vault_bundle(b_chunked, kp.private, kp.public, use_crt=True)
    chunked_dec_ms = (time.perf_counter() - t3) * 1000

    return {
        "data_size_bytes": data_size,
        "key_bits": key_size,
        "hybrid_encrypt_ms": round(hybrid_enc_ms, 2),
        "hybrid_decrypt_crt_ms": round(hybrid_dec_ms, 2),
        "chunked_encrypt_ms": round(chunked_enc_ms, 2),
        "chunked_decrypt_crt_ms": round(chunked_dec_ms, 2),
        "total_speedup": round((chunked_enc_ms + chunked_dec_ms) / max(0.01, hybrid_enc_ms + hybrid_dec_ms), 1),
    }


def audit_rsa_key(e: int, n: int, d: Optional[int] = None, p: Optional[int] = None, q: Optional[int] = None) -> dict:
    """
    Audits an RSA key configuration for common cryptographic vulnerabilities:
      1. Modulus bit length (< 1024 critical, < 2048 warning).
      2. Small public exponent (e <= 3).
      3. Wiener's Attack bound: d < (1/3) * n^(1/4).
      4. Fermat's Factorization proximity: |p - q| < 2 * n^(1/4).
      5. Algebraic consistency: p*q == n and (e*d) % phi(n) == 1.
    """
    findings = []
    risk = "SECURE"
    bits = n.bit_length()

    def elevate(level: str):
        nonlocal risk
        order = {"SECURE": 0, "WARNING": 1, "CRITICAL": 2}
        if order[level] > order[risk]:
            risk = level

    if bits < 1024:
        elevate("CRITICAL")
        findings.append({"check": "Modulus Size", "status": "CRITICAL", "detail": f"{bits}-bit modulus is trivially factorable (< 1024 bits)."})
    elif bits < 2048:
        elevate("WARNING")
        findings.append({"check": "Modulus Size", "status": "WARNING", "detail": f"{bits}-bit modulus is fine for demos, but production requires >= 2048 bits."})
    else:
        findings.append({"check": "Modulus Size", "status": "PASS", "detail": f"{bits}-bit modulus meets modern length standards."})

    if e <= 3:
        elevate("WARNING")
        findings.append({"check": "Public Exponent (e)", "status": "WARNING", "detail": f"e={e} is vulnerable to Small Exponent / Hastad Broadcast attacks if padding is weak or omitted."})
    else:
        findings.append({"check": "Public Exponent (e)", "status": "PASS", "detail": f"e={e} is safe against low-exponent root attacks."})

    n_fourth, _ = integer_nth_root(n, 4)
    wiener_bound = n_fourth // 3

    if d is not None:
        if d < wiener_bound:
            elevate("CRITICAL")
            findings.append({"check": "Wiener's Bound (d)", "status": "CRITICAL", "detail": f"d ({d.bit_length()} bits) < (1/3)*n^(1/4) ({wiener_bound.bit_length()} bits). Private key can be recovered from (e, n) via Continued Fractions!"})
        else:
            findings.append({"check": "Wiener's Bound (d)", "status": "PASS", "detail": f"d ({d.bit_length()} bits) is safely above Wiener's bound."})

    if p is not None and q is not None:
        if p * q != n:
            elevate("CRITICAL")
            findings.append({"check": "Factor Consistency", "status": "CRITICAL", "detail": "p * q != n (invalid key)."})
        else:
            diff = abs(p - q)
            fermat_bound = 2 * n_fourth
            if diff < fermat_bound:
                elevate("CRITICAL")
                findings.append({"check": "Fermat Proximity |p - q|", "status": "CRITICAL", "detail": "|p - q| < 2*n^(1/4). Modulus can be factored instantly via Fermat's Factorization!"})
            else:
                findings.append({"check": "Fermat Proximity |p - q|", "status": "PASS", "detail": "|p - q| is safely separated."})

            if d is not None:
                phi = (p - 1) * (q - 1)
                if (e * d) % phi != 1:
                    elevate("CRITICAL")
                    findings.append({"check": "Key Math (e*d mod phi)", "status": "CRITICAL", "detail": "e * d != 1 (mod phi(n))."})
                else:
                    findings.append({"check": "Key Math (e*d mod phi)", "status": "PASS", "detail": "e * d == 1 (mod phi(n)) verified."})

    return {"overall_status": risk, "modulus_bits": bits, "findings": findings}
