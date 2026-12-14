"""
rsa_attacks.py — The RSA Heist: Educational Attacks with Glass-Box Math Traces
==============================================================================
Demonstrates RSA vulnerabilities on deliberately weak, educational configurations,
returning both recovered secrets AND step-by-step mathematical traces:
  1. Challenge 1: Common Modulus Attack (Extended GCD Bezout coefficients)
  2. Challenge 2A: Small Public Exponent Attack (M^3 < n, no padding)
  3. Challenge 2B: Hastad's Broadcast Attack (CRT + e=3 across 3 recipients, even when M^3 > n_i!)
  4. Challenge 3: Wiener's Attack (Continued Fractions + Convergents table)

DISCLAIMER: For educational learning only against deliberately weak keys.
"""

import math
import secrets
from typing import Dict, List, Optional, Tuple

from rsa_vault import extended_gcd, generate_prime, integer_nth_root, mod_inverse


# =============================================================================
# CHALLENGE 1: COMMON MODULUS ATTACK
# =============================================================================

def setup_common_modulus_example(
    message: bytes = b"Journalist Leak #1", key_bits: int = 512
) -> dict:
    """Two users share modulus n, with coprime public exponents e1, e2."""
    p = generate_prime(key_bits // 2)
    q = generate_prime(key_bits // 2)
    while p == q:
        q = generate_prime(key_bits // 2)

    n = p * q
    phi_n = (p - 1) * (q - 1)

    e1, e2 = 17, 65537
    while math.gcd(e1, phi_n) != 1:
        e1 += 2
    while math.gcd(e2, phi_n) != 1 or math.gcd(e1, e2) != 1:
        e2 += 2

    m_int = int.from_bytes(message, "big")
    if m_int >= n:
        raise ValueError("Message integer must be smaller than modulus n.")

    return {
        "n": n,
        "e1": e1,
        "e2": e2,
        "c1": pow(m_int, e1, n),
        "c2": pow(m_int, e2, n),
        "original_message": message,
    }


def common_modulus_attack_with_trace(
    n: int, e1: int, e2: int, c1: int, c2: int
) -> Tuple[bytes, dict]:
    """Recovers plaintext M and returns a Glass-Box mathematical trace."""
    g, a, b = extended_gcd(e1, e2)
    if g != 1:
        raise ValueError(f"Attack requires gcd(e1, e2) == 1, got {g}.")

    def pow_signed(base: int, exp: int, mod: int) -> int:
        if exp < 0:
            return pow(mod_inverse(base, mod), -exp, mod)
        return pow(base, exp, mod)

    part1 = pow_signed(c1, a, n)
    part2 = pow_signed(c2, b, n)
    m_int = (part1 * part2) % n
    recovered = m_int.to_bytes((m_int.bit_length() + 7) // 8, "big")

    trace = {
        "gcd_e1_e2": g,
        "bezout_a": a,
        "bezout_b": b,
        "bezout_check": f"({a})*({e1}) + ({b})*({e2}) = {a * e1 + b * e2}",
        "negative_exponent_inverted": "a (using c1^-1 mod n)" if a < 0 else "b (using c2^-1 mod n)",
    }
    return recovered, trace


def common_modulus_attack(n: int, e1: int, e2: int, c1: int, c2: int) -> bytes:
    recovered, _ = common_modulus_attack_with_trace(n, e1, e2, c1, c2)
    return recovered


# =============================================================================
# CHALLENGE 2A: SMALL PUBLIC EXPONENT ATTACK (M^e < n, NO PADDING)
# =============================================================================

def setup_small_exponent_example(
    message: bytes = b"Leak@2026", key_bits: int = 1024, e: int = 3
) -> dict:
    """Uses tiny e=3 on a short unpadded message where M^3 < n."""
    while True:
        p = generate_prime(key_bits // 2)
        q = generate_prime(key_bits // 2)
        if p == q:
            continue
        phi_n = (p - 1) * (q - 1)
        if math.gcd(e, phi_n) == 1:
            n = p * q
            break

    m_int = int.from_bytes(message, "big")
    if m_int ** e >= n:
        raise ValueError("For single-ciphertext demo, M^e must be < n.")

    return {
        "n": n,
        "e": e,
        "c": pow(m_int, e, n),
        "original_message": message,
    }


def small_exponent_attack(c: int, e: int) -> bytes:
    m_int, exact = integer_nth_root(c, e)
    if not exact:
        raise ValueError("c is not an exact e-th power.")
    return m_int.to_bytes((m_int.bit_length() + 7) // 8, "big")


# =============================================================================
# CHALLENGE 2B: HASTAD'S BROADCAST ATTACK (CRT + e=3, EVEN WHEN M^3 > n_i!)
# =============================================================================

def setup_hastad_broadcast_example(
    message: bytes = b"CONFIDENTIAL: Broadcast Evidence #2026!",
    key_bits: int = 512,
    e: int = 3,
) -> dict:
    """
    Deliberately vulnerable broadcast setup:
    The same unpadded message M is sent to 3 recipients with distinct moduli
    (n1, n2, n3) and the same small exponent e=3.
    Even though M^3 > n_i (so single-ciphertext cube root FAILS!), CRT recovers M^3 mod (n1*n2*n3).
    """
    moduli = []
    ciphertexts = []
    m_int = int.from_bytes(message, "big")

    while len(moduli) < 3:
        p = generate_prime(key_bits // 2)
        q = generate_prime(key_bits // 2)
        if p == q:
            continue
        phi_n = (p - 1) * (q - 1)
        if math.gcd(e, phi_n) != 1:
            continue
        n = p * q
        if m_int >= n:
            raise ValueError("Message must be < n_i.")
        if any(math.gcd(n, existing) != 1 for existing in moduli):
            continue
        moduli.append(n)
        ciphertexts.append(pow(m_int, e, n))

    return {
        "e": e,
        "moduli": moduli,
        "ciphertexts": ciphertexts,
        "m_cubed_exceeds_n1": (m_int ** e) > moduli[0],
        "original_message": message,
    }


def hastad_broadcast_attack_with_trace(
    moduli: List[int], ciphertexts: List[int], e: int = 3
) -> Tuple[bytes, dict]:
    """
    Applies Chinese Remainder Theorem (CRT) to combine (c1, n1), (c2, n2), (c3, n3):
      N = n1 * n2 * n3
      C = sum(c_i * M_i * (M_i^-1 mod n_i)) mod N   where M_i = N // n_i
    Since M < n_i for all i, M^3 < N, so C == M^3 over the integers!
    Taking exact integer cube root of C recovers M.
    """
    if len(moduli) < e or len(ciphertexts) < e:
        raise ValueError(f"Need at least {e} moduli/ciphertexts.")

    n_prod = 1
    for n_i in moduli[:e]:
        n_prod *= n_i

    combined_c = 0
    crt_terms = []
    for idx, (c_i, n_i) in enumerate(zip(ciphertexts[:e], moduli[:e])):
        m_i = n_prod // n_i
        inv_i = mod_inverse(m_i, n_i)
        combined_c = (combined_c + c_i * m_i * inv_i) % n_prod
        crt_terms.append({
            "recipient": idx + 1,
            "n_bits": n_i.bit_length(),
            "M_i_bits": m_i.bit_length(),
        })

    m_int, exact = integer_nth_root(combined_c, e)
    if not exact:
        raise ValueError("Combined CRT value is not an exact e-th power.")

    recovered = m_int.to_bytes((m_int.bit_length() + 7) // 8, "big")
    trace = {
        "combined_modulus_N_bits": n_prod.bit_length(),
        "crt_terms": crt_terms,
        "exact_cube_root_found": exact,
    }
    return recovered, trace


# =============================================================================
# CHALLENGE 3: WIENER'S ATTACK (CONTINUED FRACTIONS + CONVERGENTS TABLE)
# =============================================================================

def setup_wiener_example(key_bits: int = 512) -> dict:
    """Generates p, q with q < p < 2q and small d < (1/3) * n^(1/4)."""
    half_bits = key_bits // 2
    while True:
        q = generate_prime(half_bits)
        p = generate_prime(half_bits)
        if p < q:
            p, q = q, p
        if p >= 2 * q or p == q:
            continue

        n = p * q
        phi_n = (p - 1) * (q - 1)
        n_fourth_root, _ = integer_nth_root(n, 4)
        max_d = max(5, n_fourth_root // 3 - 1)

        for _ in range(100):
            d = secrets.randbelow(max_d - 3) + 3
            if d % 2 == 0:
                d += 1
            if d < max_d and math.gcd(d, phi_n) == 1:
                e = mod_inverse(d, phi_n)
                return {
                    "n": n,
                    "e": e,
                    "true_d": d,
                    "true_p": p,
                    "true_q": q,
                    "wiener_bound": max_d,
                }


def _continued_fraction(num: int, den: int) -> List[int]:
    cf = []
    while den != 0:
        q = num // den
        cf.append(q)
        num, den = den, num - q * den
    return cf


def _convergents(cf: List[int]) -> List[Tuple[int, int]]:
    convs = []
    h_prev, h_curr = 0, 1
    k_prev, k_curr = 1, 0
    for a in cf:
        h_next = a * h_curr + h_prev
        k_next = a * k_curr + k_prev
        convs.append((h_next, k_next))
        h_prev, h_curr = h_curr, h_next
        k_prev, k_curr = k_curr, k_next
    return convs


def wiener_attack_with_trace(e: int, n: int) -> Tuple[Optional[Tuple[int, int, int]], dict]:
    """Recovers (d, p, q) and logs every convergent tested for Glass-Box inspection."""
    cf = _continued_fraction(e, n)
    steps = []
    result = None

    for idx, (k, d_cand) in enumerate(_convergents(cf)):
        if k == 0 or d_cand % 2 == 0:
            steps.append({"step": idx + 1, "k": str(k), "d_cand": str(d_cand), "status": "SKIPPED (k=0 or even d)"})
            continue
        if (e * d_cand - 1) % k != 0:
            steps.append({"step": idx + 1, "k": str(k), "d_cand": str(d_cand), "status": "REJECTED (k does not divide e*d-1)"})
            continue

        phi_cand = (e * d_cand - 1) // k
        s = n - phi_cand + 1
        discriminant = s * s - 4 * n
        if discriminant < 0:
            steps.append({"step": idx + 1, "k": str(k), "d_cand": str(d_cand), "status": "REJECTED (negative discriminant)"})
            continue

        sqrt_disc = math.isqrt(discriminant)
        if sqrt_disc * sqrt_disc != discriminant:
            steps.append({"step": idx + 1, "k": str(k), "d_cand": str(d_cand), "status": "REJECTED (non-square discriminant)"})
            continue

        if (s + sqrt_disc) % 2 == 0:
            p_cand = (s + sqrt_disc) // 2
            q_cand = (s - sqrt_disc) // 2
            if p_cand * q_cand == n:
                steps.append({"step": idx + 1, "k": str(k), "d_cand": str(d_cand), "status": "MATCH! (p*q == n)"})
                result = (d_cand, p_cand, q_cand)
                break

    trace = {
        "continued_fraction_prefix": cf[:20],
        "total_cf_terms": len(cf),
        "convergents_tested": steps,
    }
    return result, trace


def wiener_attack(e: int, n: int) -> Optional[Tuple[int, int, int]]:
    res, _ = wiener_attack_with_trace(e, n)
    return res


# =============================================================================
# CHALLENGE 4: FERMAT FACTORIZATION ATTACK (|p - q| TOO SMALL)
# =============================================================================

def setup_fermat_example(key_bits: int = 512, max_offset: int = 4096) -> dict:
    """
    Generates primes p and q that are dangerously close together (|p - q| small),
    making n = p * q vulnerable to Fermat's difference-of-squares factorization.
    """
    from rsa_vault import is_probable_prime

    half_bits = key_bits // 2
    p = generate_prime(half_bits)
    step = (secrets.randbelow(max_offset // 2) + 1) * 2
    q = p + step
    while not is_probable_prime(q):
        q += 2

    n = p * q
    phi_n = (p - 1) * (q - 1)
    e = 65537
    while math.gcd(e, phi_n) != 1:
        e += 2
    d = mod_inverse(e, phi_n)
    return {
        "n": n,
        "e": e,
        "true_p": p,
        "true_q": q,
        "true_d": d,
        "delta_pq": abs(q - p),
    }


def fermat_factorization_attack_with_trace(
    n: int, max_steps: int = 500000
) -> Tuple[Optional[Tuple[int, int]], dict]:
    """
    Factors n = a^2 - b^2 = (a + b)(a - b) starting from ceil(sqrt(n)).
    """
    a = math.isqrt(n)
    if a * a < n:
        a += 1
    start_a = a

    for step in range(1, max_steps + 1):
        b2 = a * a - n
        b, exact = integer_nth_root(b2, 2)
        if exact:
            p = a + b
            q = a - b
            return (p, q), {
                "steps": step,
                "start_a_bits": start_a.bit_length(),
                "final_a_bits": a.bit_length(),
                "b": b,
                "delta_pq": abs(p - q),
                "n_bits": n.bit_length(),
            }
        a += 1

    return None, {"steps": max_steps, "error": "Max steps exceeded."}
